# Timberhouse staff activity in Discord

The report ranks the top 10 employee numbers by all-time saved clocked-in time. Employee IDs in the shift ledger are not Roblox user IDs, so the report does not look up Roblox usernames. It omits Discord identities and pay; the shift ledger does not contain Discord names. In the Back Room, the owner can also view Staff Activity at any time.

1. Install and publish the Timberhouse Time Clock update. Issue an employee card and complete a shift in a published server to create the ledger.
2. In Roblox Creator Dashboard, create an Open Cloud API key restricted to this experience, with Data Stores Read Entry access. Use the experience's **universe ID**.
3. In a private Discord staff channel you manage, create a webhook under **Edit Channel → Integrations**.
4. Put this folder's files in a private GitHub repo. Include the hidden `.github` folder. In **Settings → Secrets and variables → Actions**, set these repository values.

| Name | Type | Value |
| --- | --- | --- |
| ROBLOX_UNIVERSE_ID | Variable | Your experience's universe ID |
| ROBLOX_OPEN_CLOUD_KEY | Secret | Your read-only Open Cloud key |
| DISCORD_WEBHOOK_URL | Secret | The Discord channel webhook URL |
| DISCORD_MESSAGE_ID | Variable | Existing activity-board message ID, used once to replace the old board |

5. After setup, run the workflow once with the box unchecked. It creates a new board, replaces the existing board identified by `DISCORD_MESSAGE_ID`, and saves comparison state in the workflow cache.
6. Scheduled runs check the saved ledger every five minutes. When a saved total changes, they post a fresh board and delete only the previous board created by this webhook. The CEO role is pinged only when an employee crosses a whole-hour milestone (1, 2, 3 hours, etc.); ordinary data updates do not ping. Checks can be delayed by GitHub Actions, and changes are visible only after Roblox saves them to the ledger.

Treat both secret values like passwords. The Python script can also run on any always-on host with Python 3, using the same environment variables and `python3 activity.py`. For a forced fresh board, use `python3 activity.py --create`.
