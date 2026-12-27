# Build Site Pages: the two questions before a deploy

Step 4 of SKILL.md. Each is asked alone, in its own message, and the turn ends at the question. A request to build the page is not that yes, and a yes to the page is not one either.

## The photos

When Step 3 made any. **No photo reaches the org before its own yes.** A deployed or uploaded photo is public: anyone on the internet who has its address can load it, signed in or not.

1. **Show the photo folder:** each photo's name and label, and the Asset Library folder they are filed in. Name the org, and say in these words that the photos become public: anyone who has a photo's address can load it without signing in. Ask whether to put them in that org, and end the turn there.
2. **On the yes, once:** `sf project deploy start --source-dir force-app/main/default/contentassets --target-org <org-alias>`, then `asset_files.py ... finish --target-org <org-alias>`. For an org you do not deploy source to, `asset_files.py ... upload --target-org <org-alias> --public-yes` does both (the flag only after that yes).
3. **On a no,** no photo goes in, and the pages that name them show a broken picture until one does: say so.

## The site's public access

When the generator's Site access line says the site is not public. Asked before the page's own question.

1. **Name the site and the org,** and say in these words what the yes does: once the site is public, anyone on the internet can open every page that follows the site's default access, without signing in. Ask whether to make the site public, and end the turn there.
2. **On the yes,** run the `--entire-site` run again with `--public-yes`; on an Aura site the person turns on Public Access in Experience Builder.
3. **On a no,** nothing is written: a guest lands on the login page, and the report says so.

A pulled folder without the setting: [guest-access.md](guest-access.md), The site and the guest user.
