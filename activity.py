"""Read saved Timberhouse shifts and update a single Discord message."""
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
            return json.load(response)
    except HTTPError as error:
        raise SystemExit(f"{service} returned HTTP {error.code}. Check its credentials and settings.") from None
    except (URLError, TimeoutError, ValueError):
        raise SystemExit(f"{service} returned no readable response.") from None


def roblox_usernames(employee_ids):
    response = request(
        "Roblox Users",
        "https://users.roblox.com/v1/users",
        method="POST",
        headers={"Content-Type": "application/json"},
        payload={"userIds": [int(employee_id) for employee_id in employee_ids]},
    )
    if not isinstance(response, dict) or not isinstance(response.get("data"), list):
        raise SystemExit("Roblox Users returned an unexpected response.")
    usernames = {}
    for user in response["data"]:
        if isinstance(user, dict) and type(user.get("id")) is int and isinstance(user.get("name"), str):
            usernames[str(user["id"])] = user["name"]
    return usernames


def report(records):
    if not isinstance(records, dict):
        raise SystemExit("Unexpected shift ledger format.")
    ranks = []
    for row in records.values():
        if not isinstance(row, dict):
            continue
        employee = row.get("employeeId")
        seconds = row.get("seconds")
        if isinstance(employee, str) and re.fullmatch(r"[0-9]{8}", employee) and type(seconds) is int and seconds > 0:
            ranks.append((seconds, employee))
    ranks.sort(key=lambda row: (-row[0], row[1]))
    lines = ["**Timberhouse | Most active employees**", "All-time saved shift hours"]
    usernames = roblox_usernames([employee for _, employee in ranks[:10]]) if ranks else {}
    for index, (seconds, employee) in enumerate(ranks[:10], 1):
        hours, minutes = divmod(seconds // 60, 60)
        name = usernames.get(employee, f"Roblox user #{employee}")
        lines.append(f"{index}. {name} (#{employee}) — {hours}h {minutes:02}m")
    if not ranks:
        lines.append("No completed or checkpointed shift time yet.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true", help="Create the initial Discord message")
    args = parser.parse_args()
    universe = os.environ.get("ROBLOX_UNIVERSE_ID", "")
    key = os.environ.get("ROBLOX_OPEN_CLOUD_KEY", "")
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "")
    message_id = os.environ.get("DISCORD_MESSAGE_ID", "")
    ceo_role_id = os.environ.get("DISCORD_CEO_ROLE_ID", "")
    if not re.fullmatch(r"[0-9]+", universe) or not key:
        raise SystemExit("Set the Roblox universe ID and read-only Open Cloud key.")
    if not re.fullmatch(r"https://discord\.com/api/webhooks/[0-9]+/[\w-]+", webhook, re.ASCII):
        raise SystemExit("Set the Discord channel webhook URL.")
    if not re.fullmatch(r"[0-9]+", ceo_role_id):
        raise SystemExit("Set the Discord CEO role ID.")
    if args.create and message_id:
        raise SystemExit("Clear DISCORD_MESSAGE_ID before intentionally creating a new message.")
    if not args.create and not re.fullmatch(r"[0-9]+", message_id):
        raise SystemExit("Set DISCORD_MESSAGE_ID or run once with --create.")
    query = urlencode({"datastoreName": "TimberhouseShiftLedger1", "entryKey": "ledger"})
    url = f"https://apis.roblox.com/datastores/v1/universes/{universe}/standard-datastores/datastore/entries/entry?{query}"
    shift_data = request("Roblox Open Cloud", url, headers={"x-api-key": key})
    role_mention = f"<@&{ceo_role_id}>"
    payload = {
        "content": f"{role_mention}\n{report(shift_data)}",
        "allowed_mentions": {"parse": [], "roles": [ceo_role_id]},
    }
    headers = {"Content-Type": "application/json", "User-Agent": "TimberhouseActivity/1.0"}
    if args.create:
        result = request("Discord", webhook + "?wait=true", "POST", headers, payload)
        print("Set DISCORD_MESSAGE_ID to", result["id"])
    else:
        request("Discord", webhook + "/messages/" + message_id, "PATCH", headers, payload)
        request("Discord", webhook + "?wait=true", "POST", headers, {
            "content": f"{role_mention} The daily staff activity report has been updated.",
            "allowed_mentions": {"parse": [], "roles": [ceo_role_id]},
        })
        print("Updated the Timberhouse activity message.")


if __name__ == "__main__":
    main()
