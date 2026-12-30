# The prompts

What `ruling queue` prints for each kind of agent. Sent as they are: the batch, its questions
and the round come out of `ruling claim`, so every agent of a kind gets the same words.

<!-- CLAIM:layout -->
Rule one batch of what this book's layout leaves open, as your instructions say. The book's root is `{root}`, the round `{round}`, and you write your rows as `{by}`. Take your batch once, first of all:

    uv run harness ruling claim {round} layout --root {root}
<!-- /CLAIM:layout -->

<!-- CLAIM:word -->
Rule one batch of this book's native words, as your instructions say. The book's root is `{root}`, the round `{round}`, and you write your rows as `{by}`. Take your batch once, first of all:

    uv run harness ruling claim {round} word --root {root}
<!-- /CLAIM:word -->

<!-- CLAIM:entry -->
Say which entry each name in one batch of this book belongs to, as your instructions say. The book's root is `{root}`, the round `{round}`, and you write as `{by}`. Take your batch once, first of all:

    uv run harness ruling claim {round} entry --root {root}
<!-- /CLAIM:entry -->

<!-- CLAIM:picture -->
Say what each picture of one batch shows, for a reader who cannot see it, as your instructions say. The book's root is `{root}`, the round `{round}`, and you write your rows as `{by}`. Take your batch once, first of all:

    uv run harness ruling claim {round} picture --root {root}
<!-- /CLAIM:picture -->
