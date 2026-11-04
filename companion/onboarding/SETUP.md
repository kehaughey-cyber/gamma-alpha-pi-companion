# Getting it running

You do not need to be technical. You install one thing by hand — Claude Code — and let it
do the rest. Plan for about 20–30 minutes the first time, less if you already have the
tools. If you get stuck on any step, stop and text Kevin; a snag here is setup, not you.

## What you need

- A computer (Windows or Mac).
- A **Claude account** (the same kind you would use for Claude normally).
- **Claude Code** installed. Get it here: https://claude.com/claude-code — follow their
  install instructions for your computer and sign in with your Claude account.

That is the only thing you install yourself. Claude Code can set up everything else.

## Step 1 — Open Claude Code in a new, empty folder

Make a new folder somewhere easy to find (e.g. a folder called `gap` in your Documents),
and open Claude Code so it is working inside that folder. (In the Claude Code app, open
the folder; from a terminal, `cd` into it and run `claude`.)

## Step 2 — Paste this one message

Copy the message below and send it to Claude Code as-is:

> Clone https://github.com/kehaughey-cyber/gamma-alpha-pi-companion into this folder. First
> check I have Git and Python 3.11 or newer, and if I don't, walk me through installing them. Then
> read companion/dogfood/adapters/claude-code.md and start a GAP Companion session for me —
> I have not read the corpus.

Claude Code will download the files, check for the two tools it needs (and help you install
either one you are missing), and then begin your first session.

## Step 3 — Allow it to work

Claude Code will ask your permission to run commands and to read and write files **inside
that folder**. That is expected and safe — say yes/allow when it asks. It is working only
in the folder you made; it is not touching the rest of your computer.

## When you come back later

You do not start over, and you do not need to remember any instructions. Open Claude Code in
the same folder and type:

> /walk

Start typing `/` and it shows up in the menu — pick it. It picks your walk up right where you
left off. (The very first time, use the one paste above; after that, `/walk` is all you need.)

## A note on what stays where

Everything you say in a session is saved **on your computer**, in that folder, and is not
uploaded to Kevin or committed back to the shared files. The conversation itself runs
through your own Claude account, the same as any other time you use Claude. See `WELCOME.md`
for the plain-language version of this.

If anything here does not match what you see on screen, that is exactly the kind of friction
worth telling Kevin about.
