"""'hamwan-posting-pipeline': Mailman's built-in posting pipeline plus 'hamwan-original-from'.

The handler list is taken from Mailman's own PostingPipeline when Mailman starts, so Mailman
upgrades that change the built-in pipeline are picked up; only the extra handler is inserted, just
before 'dmarc'.  Lists use it through their posting_pipeline setting (the mail role sets it on
every list; see roles/mail/README.md).
"""

from mailman.pipelines.builtin import PostingPipeline
from public import public

NAME = 'hamwan-posting-pipeline'


def _handlers():
    handlers = []
    for handler in PostingPipeline._default_handlers:
        if handler == 'dmarc':
            handlers.append('hamwan-original-from')
        handlers.append(handler)
    if 'hamwan-original-from' not in handlers:
        raise RuntimeError("Mailman's posting pipeline has no 'dmarc' handler")
    return tuple(handlers)


@public
class HamWANPostingPipeline(PostingPipeline):
    """The built-in posting pipeline, plus X-Original-From before DMARC mitigation."""

    name = NAME
    description = ('The built-in posting pipeline, plus X-Original-From when From: is '
                   'rewritten (HamWAN).')
    _default_handlers = _handlers()
