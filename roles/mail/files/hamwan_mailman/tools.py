"""Helpers the mail role runs through `mailman shell` (as the list user).

  mailman shell -r hamwan_mailman.tools.loaded
      prints "loaded" when Mailman has the HamWAN pipeline and handler.
  mailman shell -l '^.*$' -r hamwan_mailman.tools.pipeline check|apply
      for each list: prints "ok <list>" when it already uses the HamWAN pipeline, otherwise
      "change <list> <old> -> <new>", and with "apply" also makes the change (committed by
      `mailman shell`).
"""

from mailman.config import config

from hamwan_mailman.pipelines.hamwan import NAME


def loaded():
    ok = NAME in config.pipelines and 'hamwan-original-from' in config.handlers
    print('loaded' if ok else 'missing')


def pipeline(mlist, mode='check'):
    if mode not in ('check', 'apply'):
        raise SystemExit('mode must be check or apply')
    if mlist.posting_pipeline == NAME:
        print('ok', mlist.fqdn_listname)
        return
    print('change', mlist.fqdn_listname, mlist.posting_pipeline, '->', NAME)
    if mode == 'apply':
        mlist.posting_pipeline = NAME
