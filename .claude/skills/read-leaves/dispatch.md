# Dispatching a batch of leaf readers

`harness leaf queue` prints **the prompt** and `harness leaf claim` **the page block**, both
rendered from the marker pairs below and never assembled by hand. The prompt names no leaf:
identity of the first turn is what caches, so each reader takes its own.

<!-- claim:begin -->

    ROOT is `{root}`. Claim a leaf with `uv run harness leaf claim --root {root}`.
    If you have no leaf-reader contract, stop and say so.

<!-- claim:end -->

### The page block `claim` prints

<!-- prompt:begin -->

    Your leaf is **{ref}**. The machine proposed {boxes} picture boxes; their
    `boxes_sha256` is `{sha}`.{note}

    Read `{root}/review/{ref}/grid.png` now.

<!-- prompt:end -->
