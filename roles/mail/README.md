# mail Role

Configures a HamWAN mail server on Debian: Postfix with postscreen, SpamAssassin through
spamass-milter, SRS (postsrsd), DKIM signing (OpenDKIM) and a weekly filter report.  Played by
`mail.yml` for the hosts in the `mail_servers` group (`inventories/psdr/mail_servers.yml`).

Clients use the service names, never a server's own name: **smtp.hamwan.net** for sending,
**mail.hamwan.net** for the mail service.  See the Mail page on hamwan.org.

## Two kinds of server

| `mail_role` | Does |
|---|---|
| `primary` (mail1.ziply.hamwan.net) | Receives mail for hamwan.org and hamwan.net and delivers it to the aliases and Mailman 3 lists; relays for HamWAN hosts; forwards with SRS. Local delivery settings are in its host_vars (`mail_postfix_host_settings`). |
| `backup` (the Westin server) | Backup MX (priority 20) and backup relay.  Accepts mail for the HamWAN domains **only for recipients that exist on the primary** and passes it to the primary (`transport`).  Same filtering as the primary. |

A backup MX that accepted any address would let spam bypass the primary's recipient checks and
later bounce it to forged senders.  So a backup's recipient list is read from the primary on each
run (aliases at both domains, Mailman list addresses, and the SRS bounce pattern), and the play
stops rather than install an empty list.  **Rerun the play on the backup after aliases or lists
change on the primary.**

## Filtering

| Stage | What | Switch (host_vars) |
|---|---|---|
| Connection (postscreen) | Clients scored against Spamhaus ZEN (3), Mailspike (2), DNSWL (-2); threshold 3 | `mail_dnsbl_action`: `ignore` logs only, `enforce` refuses |
| Sender checks | Invalid HELO, non-FQDN sender, unknown sender domain | `mail_sender_checks_enforce`, `mail_helo_required` |
| Content (SpamAssassin) | Score and `X-Spam-*` headers; never rejects | `mail_spam_tag_subject` adds `mail_spam_subject_tag` to flagged subjects |

HamWAN address space (`mail_unfiltered_networks`, 44.25.0.0/16) is never screened or scored.  Read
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
  `dnsblog`, `tlsproxy`), changed with `postconf -M`.
- Postfix is reloaded only after `postfix check` passes.

## Not managed here

Mailman 3, nginx, the aliases themselves (`/etc/aliases`, edited by hand on the primary), certbot
certificate issuance and DNS records.

## Variables

See `defaults/main.yml`; every variable is described there.  The values for mail1 are in
`host_vars/mail1.ziply.hamwan.net.yml`.
