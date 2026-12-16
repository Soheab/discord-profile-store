class ProfileLimitError(ValueError):
    """Saving another snapshot would go past a cap from ``[limits]``."""
