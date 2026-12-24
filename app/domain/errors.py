class PlanError(Exception):
    """Kullanıcıya gösterilebilen iş kuralı hatası."""


class NotFoundError(PlanError):
    pass
