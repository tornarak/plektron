# Dispatching a batch of zone reviewers

`harness zones queue` prints **the prompt** and `harness zones claim` prints **the
page block**. Both are rendered from the marker pairs below and never assembled by
hand. The prompt names no page: identity of the first turn is what caches, so each
reviewer takes its own refs with `zones claim`. `{conventions}` is the workspace's
`config/zoning.md` and then the text's own, whole (`dispatch.zoning_conventions`).

<!-- claim:begin -->

    ROOT is `{root}`. Claim a page with `uv run harness zones claim --root {root}`.
    If you have no zones-reviewer contract, stop and say so.

    The conventions of this text follow. They bind every page, and where one differs
    from a type's description, the convention holds.

    {conventions}

<!-- claim:end -->

### The page block `claim` prints

Everything true of one page in particular, and nothing else. The standing rules
live in the agent body.

<!-- prompt:begin -->

    Your page is **{ref}**. The machine's file holds {bands} bands; {unbanded} lines
    are in no band. Its flags: {flags}.{note}

    Run `uv run harness zones bands {ref} --root {root}` now.

<!-- prompt:end -->
