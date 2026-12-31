# iPhone Shortcut setup

## One-tap install

**[Add the Shortcut to your iPhone](https://www.icloud.com/shortcuts/b4bf6def602747d98cd6c00ad7d6abf1)** (opens in the Shortcuts app). The same file is in this repo: [`shortcuts/SpendMap-Sync.shortcut`](../shortcuts/SpendMap-Sync.shortcut).

After adding it:
1. Open the shortcut and find the last action, **Append to Text File**. Set its folder to **iCloud Drive, then SpendMap**, with file path `bank-sms.txt`. The shortcut points at the folder on the author's phone, so you must choose yours once.
2. Run it once and choose **Always Allow** when iOS asks about sharing messages with the file.
3. Check that the file `iCloud Drive/SpendMap/bank-sms.txt` fills in on your Mac.

The ready-made shortcut looks at the **last 14 days** of messages, which is right for everyday syncing. To bring in older history once, change "14 days" in the first action to "6 months" (or more), run it, then set it back.

The steps below describe how it is built, in case you want to adapt it.

The Shortcut reads your recent messages, keeps only bank debit and credit alerts, and appends them to a text file in iCloud Drive. Spend Map watches that file.

The Shortcuts app cannot export a shortcut as a file from a script, so this guide describes how to build it by hand. If you export or share your own copy ("Share, Copy iCloud Link"), you can add that link here.

## Before you start

1. Turn on **iCloud Drive** on the iPhone (Settings, your name, iCloud, iCloud Drive) and on the Mac, with the same Apple ID.
2. Start Spend Map once on the Mac. It creates the folder `iCloud Drive/SpendMap`.
3. Make sure the folder shows up in the Files app on the iPhone (pull down to refresh).

## Build the shortcut "SpendMap Backfill"

Create a new shortcut and add these actions in this order.

1. **Find Messages**
   - Filter: **Date, is in the last, 3, months** (change the number later for older history).
   - Sort by **Date**, order **Latest First**. Leave **Limit** off.
   - Do not rely on a "Body contains" filter. In testing it did not filter, and it let OTPs and other companies' texts through.
2. **Repeat with Each** (item: the messages from step 1).
3. Inside the loop, **Text** with exactly these three lines plus the message, using the variable picker for the parts in brackets:
   ```
   #SMS#
   Date: [Repeat Item, property Date]
   Sender: [Repeat Item, property Conversation]
   [Repeat Item, property Body]
   ```
   Use the property **Conversation** for the sender. The property called Sender came out empty for bank SMS.
4. **Match Text**, pattern `debited|credited|transferred`, input the **Text** from step 3.
5. **If**, input **Matches**, property **Text Match**, condition **has any value**.
6. Inside the If, **Append to Text File**
   - text: the **Text** from step 3
   - destination folder: **iCloud Drive, SpendMap**
   - file path: `bank-sms.txt`
   - **Make New Line** on
7. Make sure **End If** and **End Repeat** close in that order (If inside Repeat).

Tips for building it on the phone: new actions are added at the end, so drag them into place by pressing and holding the action's title. If an action's input shows red text, the variable is out of scope. Tap it, choose Clear Variable, and pick the right variable again.

## First run

1. Run the shortcut with the play button.
2. iOS asks "Allow ... to append N messages to a text file?" Choose **Always Allow**. Choosing Allow Once means it asks every time.
3. Wait one to four minutes. iCloud sync is not instant. Then open the dashboard. Transactions appear on their own.

The file is called `bank-sms.txt` in `iCloud Drive/SpendMap`. Do not edit it by hand: iCloud may restore the phone's copy over your edit.

## Getting your history (the backlog)

Run the shortcut with a larger window, one step at a time, and check the dashboard each time:

| Run | Change step 1 to |
|---|---|
| 1 | last 3 months |
| 2 | last 6 months |
| 3 | last 12 months |
| 4 | last 2 to 5 years, if your phone keeps messages that long |

Re-running is safe: Spend Map ignores messages it has already stored. If a large run is interrupted ("Shortcuts was interrupted"), use a smaller window.

The phone can only provide messages it still stores. Check Settings, Messages, Keep Messages.

## Live updates (tested end to end)

Tested with two real bank texts (one PNB, one DBS): both appeared on the dashboard about three minutes after the text, mostly iCloud's delay, with no tap. Two automations run the same Shortcut the moment a matching text arrives, so nothing needs a tap. They reuse the Shortcut above, whose 14-day window and duplicate checking make a repeat run harmless.

1. Shortcuts, open the **Library**, tap **Automation**.
2. Tap the **+** at the bottom. On recent iOS versions this opens an empty shortcut with an action list. Tap the **Automation** chip, then **Message**.
3. Change the filter from **Sender** to **Message**, so it reads **Message contains** `debited`.
4. Add the action **Run Shortcut** and choose **SpendMap Backfill**.
5. Tap the small arrow next to "When I receive a message". Check that **Automation** is on and **Confirm Before Run** is off. iOS may ask you once to confirm running without asking.
6. Rename it (for example "SpendMap on debited"). Duplicate it, change the word to `credited`, turn **Automation** on in the copy (duplicates start switched off), and rename it.

Notes: the Mac tidies the inbox file by itself, because each run re-adds recent messages. A matching word in any text (not only a bank's) starts a run; non-bank texts are filtered out by the Shortcut.

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| Nothing appears on the dashboard | Wait a few minutes for iCloud. Check Setup tab, "iPhone Shortcut feed" says watching. Check the file exists on the Mac. |
| The phone asks permission every run | You chose Allow Once. Run again and choose Always Allow. |
| OTPs or non-bank texts in the file | Step 1 is using a Body filter, or the If in steps 4 to 6 is missing or checks the wrong variable. |
| A bank's messages are skipped | The wording is new. See "Teaching it a new SMS layout" in the README. |
| iPhone says the folder is not available | iCloud Drive is off on the iPhone, or the folder has not synced yet. |
| Merchant shows "Unknown" | The SMS names no merchant. Pick a category once and tick Remember. |
