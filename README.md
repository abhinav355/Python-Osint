# Python-OSINT

<p align="center">
  <img src="Prs.png" width="900">
</p>

<h1 align="center">Python OSINT</h1>

<p align="center">
  For stalking people.
  <br>
  I mean... finding publicly available information. I guess that's legal anyway.
</p>

---

## What is this?

So, I built an OSINT tool in Python.

Basically, I wanted to make something that could search for publicly available information without having to open 50 different websites manually.

It has two modes: Easy AI Mode and Manual Mode. You can either let the program guide you or do everything yourself.

Also, I made it terminal-based because terminal art looks cool. That's it. That's the reason.

## How to run it

Download these four files and put them in the same folder:

```text
Main.py
osint.py
Ai.py
report.py
```

Install the dependency:

```bash
pip install requests
```

Now run:

```bash
python Main.py
```

And you're in.

## How to use

When you launch it, you'll get two options:

```text
1. Easy AI Mode
2. Manual Mode
```

**Easy AI Mode**

Press `1`. Answer the questions and let the program handle the research workflow. Pretty straightforward, nothing much to explain here.

**Manual Mode**

Press `2`. You control everything through commands.

And if you ever get stuck, just type:

```text
help
```

Seriously, even inside OSINT mode or deep mode, help is there to guide you.

### Some commands

| Command | What it does |
|---|---|
| `help` | Shows available commands |
| `hunt` | Automatically detects a suitable command |
| `search` | Username search |
| `email` | Email analysis |
| `phone` | Phone analysis |
| `web` | Web search |
| `dork` | Google dorks |
| `deep` | Deep research |
| `wayback` | Archived information |
| `vault` | Saved research |
| `webreport` | Generates an HTML report |
| `theme` | Changes terminal themes |
| `doctor` | Checks the setup |

## The report.html thing

When you're done with your research, you can generate an HTML report.

Just type:

```text
webreport target_name
```

It creates an HTML file that you can open in your browser.

I added this because looking at a huge amount of terminal output isn't exactly enjoyable. The report organizes the collected findings into something much easier to read.

## How I made it

I didn't want one gigantic Python file containing everything, so I split the project into four parts.

- **Main.py:** The main interface. Handles the terminal, ASCII art, themes, commands and connects the other files.
- **osint.py:** Handles the guided mode, questions, research plans and data collection.
- **Ai.py:** Handles analysis of collected information, patterns, identities and connections.
- **report.py:** Takes the collected JSON data and turns it into an HTML report.

The project uses Python, Requests, JSON, HTML and CSS. There's also optional AI integration.

## Why I made it

Honestly, I wanted to build something interesting instead of just writing another basic Python calculator.

I got to experiment with terminal interfaces, automation, OSINT, data handling and AI analysis while building it.

And I think it turned out pretty cool.

---

**Made by Abhinav**
My lappy says love u <3

