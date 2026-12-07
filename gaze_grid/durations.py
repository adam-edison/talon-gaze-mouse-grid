"""Duration settings such as "2000ms" or "1.5s", converted to milliseconds."""


def duration_ms(text):
    """Return the duration in milliseconds for a setting such as "2000ms" or "1.5s"."""
    value = text.strip()
    if value.endswith("ms"):
        return float(value[:-2])

    if value.endswith("s"):
        return float(value[:-1]) * 1000

    raise ValueError(f'Duration "{text}" needs a unit, such as "2000ms" or "2s"')
