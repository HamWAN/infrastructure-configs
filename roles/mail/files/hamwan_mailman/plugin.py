"""Mailman plugin class for the HamWAN additions.

Mailman loads it from /etc/mailman3/mailman.cfg:

    [plugin.hamwan_mailman]
    class: hamwan_mailman.plugin.HamWANPlugin
    enabled: yes

and then finds the handler and pipeline in this package's handlers/ and pipelines/ subpackages.
"""

from mailman.interfaces.plugin import IPlugin
from public import public
from zope.interface import implementer


@public
@implementer(IPlugin)
class HamWANPlugin:
    """No hooks and no REST resource: the plugin only supplies a handler and a pipeline."""

    resource = None

    def pre_hook(self):
        pass

    def post_hook(self):
        pass
