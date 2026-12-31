# Sending readers of any book

<!-- reader: page-reader -->

For a book whose `project.json` names `page-reader`. Every reader of a batch gets the one prompt
`reading queue` prints. `reading claim` gives it the book's brief and, under it, its page: a
reader cannot get a page and miss the brief, and the prompt is short and the same for all.

<!-- claim:begin -->

    The book is {root}. Run `uv run harness reading claim --root {root}`. If you have no page-reader contract, stop and say so.

<!-- claim:end -->

## The page block `claim` prints

<!-- prompt:begin -->

    Your page is **{ref}**, {lines} lines over {zones} zones. It has not been read. Every
    `lines` and `reading` command that takes `--store` takes `--store mz`.{note}

    {figures}

    What a crop of this page shows:
    {zoom}

    Places to look at, by line:
    {places}

    Words read on the pages just before this one. Reference, and no prediction about yours:
    {nearby}

<!-- prompt:end -->
