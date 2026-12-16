"""Keep the poster's From: in X-Original-From: when Mailman rewrites From:.

The HamWAN lists use DMARC mitigation "munge_from" unconditionally: Mailman replaces From: with
"<Name> via <List>" <list address> and moves the poster's address to Cc: (or Reply-To:).  Mail
clients that show an address-book name for the list address then hide who wrote the post.  This
handler runs just before Mailman's 'dmarc' handler and copies the From: header, unchanged, into
X-Original-From:, so clients and filters can show or sort by the real author.

An X-Original-From: that arrives with the post is always removed first, so the header on list mail
is only ever the one written here.  When the list will not rewrite From: (mitigation off for this
post, another action, or an anonymous list), no header is added.
"""

from mailman.interfaces.handler import IHandler
from mailman.interfaces.mailinglist import DMARCMitigateAction
from public import public
from zope.interface import implementer

HEADER = 'X-Original-From'


@public
@implementer(IHandler)
class OriginalFrom:
    """Copy From: to X-Original-From: before DMARC mitigation rewrites From:."""

    name = 'hamwan-original-from'
    description = 'Copy the poster\'s From: to X-Original-From: when From: will be rewritten.'

    def process(self, mlist, msg, msgdata):
        """See `IHandler`."""
        # Never pass on a value supplied by the sender.
        del msg[HEADER]
        # The same conditions under which mailman.handlers.dmarc rewrites From:.
        if not (msgdata.get('dmarc') or mlist.dmarc_mitigate_unconditionally):
            return
        if mlist.dmarc_mitigate_action is not DMARCMitigateAction.munge_from:
            return
        if mlist.anonymous_list:
            return
        original = msg.get('From')
        if original:
            msg[HEADER] = original
