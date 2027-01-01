# Security

Please report a vulnerability privately: open the **Security** tab of this repository and choose
**Report a vulnerability**. Do not open a public issue for it.

## What is in scope

The table server listens on `127.0.0.1` only. We care about anything that lets another website, another computer or
a player's chosen name do something it should not, for example reading tiles, making moves or injecting text into a
terminal or a page.

## Known and intended

Fair play is an honour system: any program running on your own computer can ask the server for any player's tiles.

Only the latest version on `master` is supported.
