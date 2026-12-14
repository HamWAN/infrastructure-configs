"""HamWAN additions to Mailman 3 (installed by the mail role; see roles/mail/README.md).

Adds X-Original-From to list posts whose From: Mailman rewrites to the list address.

  handlers/original_from.py  the handler 'hamwan-original-from'
  pipelines/hamwan.py        'hamwan-posting-pipeline' = Mailman's built-in posting pipeline
                             with that handler just before 'dmarc'
  plugin.py                  the plugin class named in /etc/mailman3/mailman.cfg [plugin.hamwan_mailman]
  tools.py                   helpers the role runs with `mailman shell` (pipeline check / switch)
"""
