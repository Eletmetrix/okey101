# Contributing

Thank you for helping out.

1. Fork the repository and make a branch.
2. Change what you want to change, with a test for any change in behaviour.
3. Run `python -m unittest` in the project folder.
4. Open a pull request against `master` and say what changed and why.

`master` is protected: changes go in through a reviewed pull request with passing tests.

## House style

- Standard library only; no new dependencies.
- Small functions and files; moves return a new state and never change the old one.
- Changes to the rules of play: open an issue first, and update `RULES.md` with the change.
- Never write tiles to disk or to a log, and never show a player another player's hand.

## Reporting a problem

Open an issue with the command or click that went wrong, what you expected and what you got.
