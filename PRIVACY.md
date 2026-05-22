# Privacy Policy — Pinterest Board Export

_Last updated: 23 May 2026_

## Overview

Pinterest Board Export ("the App") is a personal, open-source command-line
tool used by an individual to export and back up metadata and images from
**their own** Pinterest boards. The App is run locally by the same person who
owns the Pinterest account it accesses. It is not a hosted service and has no
other users.

## What data the App accesses

Using the Pinterest API v5 with read-only scopes (`boards:read`, `pins:read`,
and optionally `user_accounts:read`), the App reads:

- the list of boards on the account holder's own Pinterest account, and
- the pins on those boards, including titles, descriptions, links, pin IDs,
  and image URLs.

## How data is used and stored

- All data is stored **locally** on the account holder's own computer, in the
  `exports/` folder (image files plus `metadata.json` / `metadata.csv`).
- OAuth access and refresh tokens are stored locally in a `.env` file on the
  same machine and are used solely to authenticate the account holder's own
  API requests.
- No data is transmitted to any third party, server, analytics service, or
  advertising network.
- The App does not create, modify, publish, or delete any Pinterest content,
  and does not run ads.

## Data sharing

None. The App does not share, sell, or disclose any data to anyone. Exported
files remain entirely under the account holder's control on their own device.

## Data retention and deletion

Exported files and stored tokens persist only on the local machine. The account
holder can delete them at any time by removing the `exports/` folder and the
`.env` file, and can revoke the App's access from Pinterest account settings.

## Contact

This is a personal tool maintained by an individual. For questions, contact the
repository owner via the project's source repository.
