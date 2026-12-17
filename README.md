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
| DISCORD_MESSAGE_ID | Variable | Set after the first run |

5. In **Actions → Timberhouse staff activity → Run workflow**, enable **Create the Discord message for first-time setup** once. Open the run log and set `DISCORD_MESSAGE_ID` to the ID it prints.
6. Run the workflow again with that box unchecked to verify the edit. Scheduled runs update the same message and post a notification pinging the CEO role every six hours at :23 UTC on GitHub's runners, including when your PC is off.

Treat both secret values like passwords. The Python script can also run on any always-on host with Python 3, using the same five environment variables and `python3 activity.py`. For the first run on that host, use `python3 activity.py --create`.
