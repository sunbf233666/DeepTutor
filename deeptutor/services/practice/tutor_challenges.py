"""Multi-step practice that uses the same corrections in the classroom and offline."""

from . import tutor_challenge_elective, tutor_challenge_functions, tutor_challenge_vectors

_MODULES = (tutor_challenge_functions, tutor_challenge_vectors, tutor_challenge_elective)
DRILLS = tuple(drill for module in _MODULES for drill in module.DRILLS)
REPAIRS = {k: v for module in _MODULES for k, v in module.REPAIRS.items()}
WORKINGS = {k: v for module in _MODULES for k, v in module.WORKINGS.items()}
MISTAKES = {k: v for module in _MODULES for k, v in module.MISTAKES.items()}
SAMPLES = {k: v for module in _MODULES for k, v in module.SAMPLES.items()}


def add_links(links: dict[str, dict[str, int]]) -> None:
    """Extend each topic by heading, preserving the exercises already attached to it."""
    for module in _MODULES:
        for name, headings in module.LINKS.items():
            targets = links.setdefault(name, {})
            if targets.keys() & headings.keys():
                raise ValueError(f"Duplicate challenge link for {name}")
            targets.update(headings)
