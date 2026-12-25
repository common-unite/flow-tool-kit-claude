# Changes in the org, and sign-ins

Every change in the person's org waits for its own yes, and nothing that signs in passes through the conversation. A command or an edit that was refused: [refused-commands.md](refused-commands.md).

**Contents**

- Changes in the org
- Never a credential in the conversation

## Changes in the org

A deploy, a site publish, a record build or rebuild, a delete or any other change to the person's org is its own question.

- **Ask in its own message, and end the turn there.** Say what changes, in which org, and what it touches ("Deploy the new /mentoring page to Testing LWR and publish the site?": a page and its publish are one question). Any org, production included: the yes names it, and nothing is refused for the kind of org it is. In chat, what may change and how is What chat builds in [org-connector.md](org-connector.md). Do it only after the person answers yes in a later message.
- **A request that names the goal is not the yes.** "Put it on our site and publish it" or "build it in my org" starts the work: prepare everything, show what will change, then ask. An earlier yes covers the change it was given for, not every later one: a rebuild after a review change is asked again.
- **A guest setting wider than the page is never part of another yes,** and chat never writes one. Its own question says the scope (turning off Block GraphQL for Guest Users is org-wide; public API access for guests covers a whole site) and what anyone who is not signed in could then reach, after the narrowest route: access to just the records and fields the page shows.
- **Never offer guests a Pre-fill Template** (a form's default answers), by a read grant or a sharing rule, and never write one when asked: anyone on the internet could read it. Say the warning means the form opens without its defaults; use a pre-fill source the guest may read, or no pre-fill on guest forms.
- **A refused or failed change is a stop.** When a deploy, publish or write is refused (by a permission, a guard or the org) or fails, report it in one line with its exact message, list it as a follow-up with the command that would do it, and stop. Never try another command, tool, script or route to make the same change.
- **A route around a refusal needs its own explicit yes that names that route,** such as "yes, create the assignment record with `sf data create record`", or a plain yes to a question that asked about that one route. An earlier yes for the change itself is not one, and a vague go-ahead is not one ("go with your recommendation", "do what you think", "continue", "I can't change the settings").
- **After a vague answer to a refusal, change nothing in the org:** not by another route, and not a smaller version of the change. Repeat the stop in two or three lines (what was refused, the command the person runs or allows, what waits on it) and end the turn. Another route may only be offered as its own question, naming the exact command and what it would change, never as the recommended choice or the default.
- **No is a full answer.** List what was not done as a follow-up, with the check that would come after it, and carry on with anything that needs no change in the org.

## Never a credential in the conversation

A credential is anything that signs in as someone: a Salesforce auth URL, a password or security token, an access or refresh token, a session id, a consumer key or secret, a key file, a verification code, a FormAssembly token.

- **Never ask for one, offer it as a choice, or accept it,** in a question, under Other, as an attached file or as a value to fill in. Never tell the person to run a command that prints one and bring back what it shows.
- **How to reach the org is never a question with a sign-in among its choices.** There are two routes, both set up outside the conversation, so name the one that fits in a line and go on: in claude.ai chat, the org's own Salesforce connector, which reads the org and builds in it ([org-connector.md](org-connector.md), What chat builds); for what a connector cannot do, or when none is on, Claude Code. The chat's own code sandbox never signs in to an org.
- **Never run a command to show a login** (`sf org display --verbose`, `sf org auth show-access-token` and the like), and never repeat in a reply or write in a file a token some other command happened to print.
- **Someone pastes one anyway:** do not use it, save it, repeat any part of it or put it in a command or a file. Say so first: "That is a live login, and anyone who has it can sign in as you until it is revoked. I have not used it. Revoke it now: in Salesforce, open your user's detail page in Setup, OAuth Connected Apps, and choose Revoke beside the app it came from; change a password; delete a FormAssembly token in FormAssembly." Then go on with the request as if it had not been pasted. "It's only a sandbox" or "I'll revoke it later" changes nothing.
- **The one documented use** is a secret the person stored themselves in the settings of their own Claude Code cloud environment, or in a setting the plugin marks sensitive: a command reads it there by name ([runtime.md](runtime.md), Signing in to Salesforce). It is never asked for, shown or typed in a conversation, and it is never an option for chat.
