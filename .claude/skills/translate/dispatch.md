# The prompts

What `translation queue` prints for each kind of agent. Sent as they are: the batch, what to
read and where to write come out of `translation claim`.

<!-- CLAIM:translator -->
Put one batch of this book into English, as your instructions say. The book's root is `{root}` and the round `{round}`. Take your batch once, first of all:

    uv run harness translation claim {round} --root {root}
<!-- /CLAIM:translator -->

<!-- CLAIM:english-editor -->
Edit one batch of this book's English, as your instructions say. The book's root is `{root}` and the round `{round}`. Take your batch once, first of all:

    uv run harness translation claim {round} --root {root}
<!-- /CLAIM:english-editor -->
