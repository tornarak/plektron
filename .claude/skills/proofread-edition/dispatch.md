# The prompts

What `issue queue` and `issue twice` print for each kind of agent. Sent as they are: which
batch, and which list or pages it holds, comes out of `issue claim`.

<!-- CLAIM:proofreader -->
Proofread one batch of this book's finished pages, as your instructions say. The book's root is `{root}`, the round `{round}`, and you file as `{by}`. Take your batch once, first of all:

    uv run harness issue claim {round} --root {root}
<!-- /CLAIM:proofreader -->

<!-- CLAIM:list-reader -->
Go through one list drawn from this whole book, as your instructions say. The book's root is `{root}`, the round `{round}`, and you file as `{by}`. Take your batch once, first of all:

    uv run harness issue claim {round} --root {root}
<!-- /CLAIM:list-reader -->
