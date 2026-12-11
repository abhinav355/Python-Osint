
# Python OSINT

<p align="center">
  <img src="Prs.png" width="850">
</p>

For stalking people.  
~~stalking people~~ finding people... I mean public information. 💀

So basically, I made an OSINT tool in Python that searches for publicly available information.

It has an Easy AI Mode if you don't want to deal with commands, and a Manual Mode if you do.

I originally started this just to experiment with Python. Didn't expect to spend this much time on it, but here we are.

## Running it

Download these files and put them in one folder:

```text
Main.py
osint.py
Ai.py
report.py
```

Then run:

```bash
pip install requests
python Main.py
```

That's pretty much it.

## How to use

When it opens, choose:

- `1` Easy AI Mode
- `2` Manual Mode

In Easy Mode, answer the questions and let it do its thing.

In Manual Mode, type commands. If you have no idea what you're doing, type `help`. I promise I didn't add it for decoration.

## Commands

| Command | What it does |
|---|---|
| `hunt` | Finds a command for you |
| `search` | Username search |
| `email` | Email analysis |
| `phone` | Phone analysis |
| `web` | Web search |
| `dork` | Search engine dorks |
| `deep` | Deeper research |
| `wayback` | Old archived pages |
| `vault` | Saved research |
| `webreport` | Makes an HTML report |
| `theme` | Changes the terminal look |
| `doctor` | Checks setup |

## The files

- `Main.py` - The main program. Basically where everything starts.
- `osint.py` - Handles the OSINT stuff.
- `Ai.py` - AI analysis.
- `report.py` - Turns the collected data into an HTML report.

Built with Python, Requests, JSON, HTML and CSS.

## That's it.

Started as a small experiment. Turned into something I've spent way too much time on.

Still have things I want to add, but I'm pretty happy with how it's turning out.

**Made by Abhinav**

*My laptop has suffered enough.*
