"""Read saved Timberhouse shifts and post a board when activity changes."""
import argparse
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(service, url, method="GET", headers=None, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    try:
        with build_opener(NoRedirect()).open(
            Request(url, data=data, headers=headers or {}, method=method), timeout=20
        ) as response:
            body = response.read()
            return json.loads(body) if body else None
    except HTTPError as error:
        if method == "DELETE" and error.code == 404:
            return False
        raise SystemExit(f"{service} returned HTTP {error.code}. Check its credentials and settings.") from None
    except (URLError, TimeoutError, ValueError):
        raise SystemExit(f"{service} returned no readable response.") from None


def employee_seconds(records):
    if not isinstance(records, dict):
        raise SystemExit("Unexpected shift ledger format.")
    totals = {}
    for row in records.values():
        if not isinstance(row, dict):
            continue
        employee = row.get("employeeId")
        seconds = row.get("seconds")
        if (
            isinstance(employee, str)
            and re.fullmatch(r"[0-9]{8}", employee)
            and type(seconds) is int
            and seconds >= 0
        ):
            totals[employee] = totals.get(employee, 0) + seconds
    return totals


def report(totals):
    ranks = [(seconds, employee) for employee, seconds in totals.items() if seconds > 0]
    ranks.sort(key=lambda row: (-row[0], row[1]))
    lines = ["**Timberhouse | Most active employees**", "All-time saved shift hours"]
    for index, (seconds, employee) in enumerate(ranks[:10], 1):
        hours, minutes = divmod(seconds // 60, 60)
        lines.append(f"{index}. Employee #{employee} — {hours}h {minutes:02}m")
    if not ranks:
        lines.append("No completed or checkpointed shift time yet.")
    return "\n".join(lines)


def load_state(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as state_file:
            state = json.load(state_file)
    except (OSError, ValueError):
        raise SystemExit("Could not read the saved activity state.") from None
    if (
        not isinstance(state, dict)
        or state.get("version") != 1
        or not isinstance(state.get("seconds_by_employee"), dict)
        or not isinstance(state.get("notified_hours"), dict)
        or not isinstance(state.get("pending_delete_ids"), list)
    ):
        raise SystemExit("The saved activity state has an unexpected format.")
    message_id = state.get("message_id", "")
    if not isinstance(message_id, str) or (
        message_id and not re.fullmatch(r"[0-9]+", message_id)
    ):
        raise SystemExit("The saved activity state has an invalid Discord message ID.")
    for collection in (state["seconds_by_employee"], state["notified_hours"]):
        if any(
            not isinstance(employee, str)
            or not re.fullmatch(r"[0-9]{8}", employee)
            or type(value) is not int
            or value < 0
            for employee, value in collection.items()
        ):
            raise SystemExit("The saved activity state has invalid employee data.")
    if any(
        not isinstance(item, str) or not re.fullmatch(r"[0-9]+", item)
        for item in state["pending_delete_ids"]
    ):
        raise SystemExit("The saved activity state has invalid pending message IDs.")
    return state


def save_state(path, state):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    temporary_path = path + ".tmp"
    with open(temporary_path, "w", encoding="utf-8") as state_file:
        json.dump(state, state_file, sort_keys=True)
        state_file.write("\n")
    os.replace(temporary_path, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true", help="Force a fresh activity board")
    args = parser.parse_args()
    universe = os.environ.get("ROBLOX_UNIVERSE_ID", "")
    key = os.environ.get("ROBLOX_OPEN_CLOUD_KEY", "")
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "")
    legacy_message_id = os.environ.get("DISCORD_MESSAGE_ID", "")
    ceo_role_id = os.environ.get("DISCORD_CEO_ROLE_ID", "")
    state_path = os.environ.get("ACTIVITY_STATE_PATH", ".activity-state/state.json")
    if not re.fullmatch(r"[0-9]+", universe) or not key:
        raise SystemExit("Set the Roblox universe ID and read-only Open Cloud key.")
    if not re.fullmatch(r"https://discord\.com/api/webhooks/[0-9]+/[\w-]+", webhook, re.ASCII):
        raise SystemExit("Set the Discord channel webhook URL.")
    if not re.fullmatch(r"[0-9]+", ceo_role_id):
        raise SystemExit("Set the Discord CEO role ID.")
    if legacy_message_id and not re.fullmatch(r"[0-9]+", legacy_message_id):
        raise SystemExit("DISCORD_MESSAGE_ID must be numeric when set.")
    query = urlencode({"datastoreName": "TimberhouseShiftLedger1", "entryKey": "ledger"})
    url = f"https://apis.roblox.com/datastores/v1/universes/{universe}/standard-datastores/datastore/entries/entry?{query}"
    shift_data = request("Roblox Open Cloud", url, headers={"x-api-key": key})
    current_seconds = employee_seconds(shift_data)
    state = load_state(state_path)
    headers = {"Content-Type": "application/json", "User-Agent": "TimberhouseActivity/1.0"}
    previous_seconds = state["seconds_by_employee"] if state else {}
    notified_hours = state["notified_hours"] if state else {
        employee: seconds // 3600 for employee, seconds in current_seconds.items()
    }
    pending_delete_ids = list(state["pending_delete_ids"]) if state else []
    previous_message_id = state["message_id"] if state else legacy_message_id
    changed = state is None or current_seconds != previous_seconds
    should_post = changed or args.create

    if should_post:
        milestones = []
        if state is not None:
            for employee, seconds in current_seconds.items():
                hours = seconds // 3600
                already_notified = notified_hours.get(
                    employee, previous_seconds.get(employee, 0) // 3600
                )
                if hours > already_notified:
                    milestones.extend(
                        (employee, milestone_hour)
                        for milestone_hour in range(already_notified + 1, hours + 1)
                    )
                notified_hours[employee] = max(already_notified, hours)

        new_employees = set(current_seconds) - set(previous_seconds) if state else set()
        if state is None:
            notice = "**Activity board initialized**"
        elif new_employees:
            notice = "**New shift activity recorded**"
        elif changed:
            notice = "**Staff activity updated**"
        else:
            notice = "**Activity board refreshed**"

        lines = []
        allowed_roles = []
        if milestones:
            lines.append(f"<@&{ceo_role_id}>")
            allowed_roles.append(ceo_role_id)
            for employee, hours in sorted(milestones):
                unit = "hour" if hours == 1 else "hours"
                lines.append(f"Employee #{employee} reached {hours} saved shift {unit}.")
        lines.extend((notice, "", report(current_seconds)))
        result = request("Discord", webhook + "?wait=true", "POST", headers, {
            "content": "\n".join(lines),
            "allowed_mentions": {"parse": [], "roles": allowed_roles},
        })
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("id"), str)
            or not re.fullmatch(r"[0-9]+", result["id"])
        ):
            raise SystemExit("Discord did not return the new activity message ID.")

        if previous_message_id and previous_message_id != result["id"]:
            pending_delete_ids.append(previous_message_id)
        next_message_id = result["id"]
        next_state = {
            "version": 1,
            "seconds_by_employee": current_seconds,
            "notified_hours": notified_hours,
            "message_id": next_message_id,
            "pending_delete_ids": list(dict.fromkeys(pending_delete_ids)),
        }
        save_state(state_path, next_state)
        print("Posted a new Timberhouse activity board.")
    else:
        next_state = state
        print("No saved shift data changes; leaving the activity board unchanged.")

    while next_state["pending_delete_ids"]:
        old_message_id = next_state["pending_delete_ids"][0]
        if old_message_id != next_state["message_id"]:
            deleted = request(
                "Discord", webhook + "/messages/" + old_message_id, "DELETE", headers
            )
            if deleted is False:
                print("Previous activity board was absent or not accessible to this webhook.")
            else:
                print("Deleted the previous activity board.")
        next_state["pending_delete_ids"].pop(0)
        save_state(state_path, next_state)


if __name__ == "__main__":
    main()
