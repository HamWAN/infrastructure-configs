# mail Role

Configures a HamWAN mail server on Debian: Postfix with postscreen, SpamAssassin through
spamass-milter, SRS (postsrsd), DKIM signing (OpenDKIM) and a weekly filter report.  Played by
`mail.yml` for the hosts in the `mail_servers` group (`inventories/psdr/mail_servers.yml`).

Clients use the service names, never a server's own name: **smtp.hamwan.net** for sending,
**mail.hamwan.net** for the mail service.  See the Mail page on hamwan.org.

## Two kinds of server

| `mail_role` | Does |
|---|---|
| `primary` (mail1.ziply.hamwan.net) | Receives mail for hamwan.org and hamwan.net and delivers it to the aliases and Mailman 3 lists; sends mail for the relay hosts and logged-in users; forwards with SRS. Local delivery settings are in its host_vars (`mail_postfix_host_settings`). |
| `backup` (the Westin server) | Backup MX (priority 20) and backup relay.  Accepts mail for the HamWAN domains **only for recipients that exist on the primary** and passes it to the primary (`transport`).  Same filtering as the primary. |

A backup MX that accepted any address would let spam bypass the primary's recipient checks and
later bounce it to forged senders.  So a backup's recipient list is read from the primary on each
run (aliases at both domains, Mailman list addresses, and the SRS bounce pattern), and the play
stops rather than install an empty list.  **Rerun the play on the backup after aliases or lists
change on the primary.**

## Who may send mail out

| Sender | How | Filtering |
|---|---|---|
| Relay hosts (`mail_relay_hosts`, site list in `group_vars/mail_servers.yml`) | Port 25, no login | None; DKIM-signed for hamwan.org |
| Relay networks (`mail_relay_networks`: 44.25.0.0/16) | Port 25, no login | Scored by SpamAssassin (headers only); skips postscreen and the sender checks; not DKIM-signed |
| Anyone else, with an account | Port 587, STARTTLS required, then login | Scored by SpamAssassin |
| Anyone else, no account | Mail only to hamwan.org and hamwan.net addresses | Full filtering |

A relay host can send anywhere, unfiltered and signed as HamWAN, so the list holds only
HamWAN-run servers that need it.  Any other address in a relay network can also send anywhere, but
its mail is not signed, so a member's machine cannot send mail that carries HamWAN's signature.
**A compromised machine in a relay network can send spam through this server**, held back only by
the rate limits below.  A host in neither list that tries to send elsewhere gets
a permanent `554 Relay access denied`, so its sender is told at once (`reject_unauth_destination`,
not Postfix's default `defer`).

Every client address is rate limited (`mail_client_message_rate_limit` messages and
`mail_client_recipient_rate_limit` recipients per `mail_rate_time_unit`; only loopback, which
Mailman uses, is exempt).  Over the limit the client gets a temporary error and its mail is retried
later, so nothing is lost, but a compromised host can only send a trickle.

### Accounts

Logins for port 587 are Cyrus SASL accounts in `/etc/sasldb2` on the server (none by default):

    sudo saslpasswd2 -c -f /etc/sasldb2 -u hamwan.org <name>     # asks for the password
    sudo chown root:sasl /etc/sasldb2 && sudo chmod 640 /etc/sasldb2
    sudo sasldblistusers2 -f /etc/sasldb2                        # list
    sudo saslpasswd2 -d -f /etc/sasldb2 -u hamwan.org <name>     # remove

The user logs in as `<name>@hamwan.org`.  Mail sent this way is not DKIM-signed.

## Filtering

| Stage | What | Switch (host_vars) |
|---|---|---|
| Connection (postscreen) | Clients scored against Spamhaus ZEN (3), Mailspike (2), DNSWL (-2); threshold 3 | `mail_dnsbl_action`: `ignore` logs only, `enforce` refuses |
| Sender checks | Invalid HELO, non-FQDN sender, unknown sender domain | `mail_sender_checks_enforce`, `mail_helo_required` |
| Content (SpamAssassin) | Score and `X-Spam-*` headers; never rejects | `mail_spam_tag_subject` adds `mail_spam_subject_tag` to flagged subjects |

Only the relay hosts (`mail_unfiltered_networks`, by default `mail_relay_hosts`) skip screening and scoring.  Read
the weekly report (`/usr/local/sbin/mail-filter-report`) before tightening any switch.

## Values that name people

This repository is public.  Two settings name people and are **not** kept here:

- `mail_spamassassin_allowlist`: the `whitelist_from` lines of `/etc/spamassassin/local.cf`;
- `mail_report_recipients`: who gets the weekly report.

Keep them in a private vars file and pass it with `-e @<file>`.  Without it the role leaves
`local.cf` and `/etc/cron.d/mail-filter-report` exactly as they are on the host, and says so.

No secrets are kept here either: the SRS secret (`/etc/postsrsd.secret`) and the DKIM private keys
are created on the host and never leave it.

## Setting up a new server

1. **TLS.** Get the certificate before the first run; the play stops if it is missing, so Postfix
   is never pointed at a certificate that does not exist.  The certificate name is the host name
   and it covers the service names:

       certbot certonly --nginx --cert-name <host> -d <host> -d mail.hamwan.net -d smtp.hamwan.net

   The role installs a certbot deploy hook that reloads Postfix after each renewal.
2. **host_vars.** Create `host_vars/<host>.yml` with `mail_role`, `mail_primary_host` for a
   backup, and the filtering switches.  Add the host to `inventories/psdr/mail_servers.yml`.
3. **Check run.** `ansible-playbook -i inventories/psdr mail.yml -l <host> --check --diff -e @<private file>`
   lists every main.cf setting and file that would change.
4. **Run** without `--check`.
5. **DKIM.** On the first run the role generates the server's key (selector `mail_dkim_selector`,
   default the short host name) and prints the TXT record.  Publish it in the HamWAN DNS before the
   server sends mail.  (opendkim-genkey writes `h=rsa-sha256`; publish `h=sha256` as printed.)
6. **DNS.** For a backup: an MX record at priority 20 for hamwan.org and hamwan.net, and an SPF
   entry for its address.

## How changes are made

- **main.cf** is changed one setting at a time with `postconf -e`, only where the value differs, so
  settings this role does not manage are left alone.  A check run prints each setting that would
  change, with its current and new value.
- **master.cf**: only the services in `mail_master_services` (postscreen on port 25, `smtpd pass`,
  `dnsblog`, `tlsproxy`) and the submission service (port 587), changed with `postconf -M` and
  `postconf -P`.
- Postfix is reloaded only after `postfix check` passes.

## Authentication results and ARC

Mail from outside (not loopback, not the relay hosts) passes through four milters, in this order:

| Milter | Adds | Rejects |
|---|---|---|
| spamass-milter | `X-Spam-*` headers | never |
| OpenDKIM (`mail_auth_results`) | `Authentication-Results: ...; dkim=` (and signs mail from InternalHosts) | never |
| OpenDMARC (`mail_auth_results`) | `Authentication-Results: ...; spf=` and `dmarc=` | never |
| OpenARC (`mail_arc`) | an ARC set (`ARC-Seal`, `ARC-Message-Signature`, `ARC-Authentication-Results`) sealing those results | never |

OpenDKIM first removes any Authentication-Results that claim this server's authserv-id
(`mail_authserv_id`), so a sender cannot forge them into the seal.  Forwarded mail (aliases) is
sealed on arrival and not changed afterwards, so the seal stays valid at the destination.  Mailing
list mail is sealed again by Mailman after it adds the subject prefix and footer (Mailman's `[ARC]`
section in `/etc/mailman3/mailman.cfg`, not managed here).

OpenARC is not packaged for Debian 13, so it is built from source (the maintained fork,
[flowerysong/OpenARC](https://github.com/flowerysong/OpenARC)) with `files/build-openarc.sh` in a
Debian 13 container; the script's header has the commands.  `mail_openarc_version` names the
release the server should run.  When the installed binary is missing or reports another version,
the play stops unless `-e mail_openarc_tarball=<path>` gives a build of that version; it then
installs it and restarts OpenARC.  To upgrade, raise `mail_openarc_version`, build, and run with the
tarball.  Security updates for OpenARC are not automatic: watch its releases.

The ARC key (`mail_arc_selector`) is generated on the host if missing, and the play prints its DNS
record.

## Mailman: X-Original-From

Every HamWAN list rewrites From: on posts to the list address (Mailman's DMARC mitigation
`munge_from`, applied to all posts).  Without it, posts from senders whose domains publish a DMARC
policy fail DMARC at the receiving end and are junked or refused, because the list changes the
subject and body and so breaks the sender's DKIM signature.  A post from Jane arrives as:

    From: Jane Smith via Netops <netops@hamwan.org>
    Cc: Jane Smith <jane@example.com>
    X-Original-From: Jane Smith <jane@example.com>

Some mail clients show the name from their address book instead of the name in From:, so a
member who has the list address saved as a contact sees the contact's name on every post.  The
author is still in Cc:, and `X-Original-From:` carries the poster's own From: unchanged, for
clients and filters that can show or sort by it.

How it is done (`mail_mailman_original_from`, primary only):

- `files/hamwan_mailman/` is a Mailman plugin, installed into Python's site-packages and enabled
  by a marked block in `/etc/mailman3/mailman.cfg` (`[plugin.hamwan_mailman]`).
- It adds the handler `hamwan-original-from` and the pipeline `hamwan-posting-pipeline`: Mailman's
  built-in posting pipeline with that handler just before `dmarc`.  The handler list is read from
  Mailman's own pipeline at start-up, so a Mailman upgrade that changes the built-in pipeline is
  picked up.
- Every list's `posting_pipeline` is set to `hamwan-posting-pipeline`.  **A list created later
  uses Mailman's default pipeline until the play runs again** (or run
  `runuser -u list -- mailman shell -l '^.*$' -r hamwan_mailman.tools.pipeline apply` from `/tmp`).
- The handler removes any `X-Original-From:` that arrives with a post before adding its own, so
  the header cannot be forged through the list.  It adds nothing when From: is not rewritten
  (anonymous lists, or mitigation off).
- Archives are written before this step and keep the poster's From:, so they are unchanged.

Check what Mailman has loaded and which lists use the pipeline (as root, from `/tmp`):

    runuser -u list -- mailman shell -r hamwan_mailman.tools.loaded
    runuser -u list -- mailman shell -l '^.*$' -r hamwan_mailman.tools.pipeline check

To undo: set each list back with `mailman shell` (`mlist.posting_pipeline =
'default-posting-pipeline'`), then remove the block from `mailman.cfg` and restart `mailman3`.
Pointing a list at a pipeline Mailman has not loaded stops its posts, so always switch the lists
back before removing the plugin.

## Not managed here

Mailman 3 (apart from the plugin above), nginx, the aliases themselves (`/etc/aliases`, edited by hand on the primary), certbot
certificate issuance and DNS records.

## Variables

See `defaults/main.yml`; every variable is described there.  The values for mail1 are in
`host_vars/mail1.ziply.hamwan.net.yml`.
