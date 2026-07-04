"""Tiny back-navigable step runner for the interactive wizard.

A *step* is any callable that takes the results gathered so far and returns:

  * a value  -> advance to the next step
  * ``BACK`` -> re-show the previous step (fresh; nothing is restored)
  * ``None`` -> cancel the whole flow

The same runner drives the top-level menu and a single feature's own
questions, so neither has to hardcode how many steps it has. Going Back simply
re-runs the previous step — no answers are stored to be replayed.
"""

BACK = "__back__"


def run_steps(steps):
    """Run ``steps`` left to right with Back support.

    Returns the list of step results, or ``None`` if the user cancelled or
    backed out past the first step.
    """
    results = []
    i = 0
    while i < len(steps):
        out = steps[i](results)
        if out == BACK:
            if i == 0:
                return None
            results.pop()
            i -= 1
        elif out is None:
            return None
        else:
            results.append(out)
            i += 1
    return results
