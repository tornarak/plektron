# Dispatching the readers of a printed list

The contract is `.claude/agents/apparatus-reader.md`, whole, for every text.

`harness apparatus queue LIST PP-NNN ...` prints **both prompts**, rendered from the marker pair
below and never assembled by hand. They differ by the root alone: each reader works in a copy of
the book of its own, laid out under `scratch/`, which holds the scans and no answer.

<!-- prompt:begin -->

    ROOT is `{root}`. Read the list `{list}`, which stands on these leaves: {leaves}.
    A crop of about {crop} pixels shows eight to ten of this book's lines.
    If you have no apparatus-reader contract, stop and say so.

<!-- prompt:end -->
