"""Imports every module's models so Base.metadata knows all tables.

Alembic (alembic/env.py), the app (app/main.py) and the tests import this module.
Add a line here when you create a new module with models.
"""

from app.db import stored_file  # noqa: F401
from app.db.base import Base
from app.modules.admin import models as admin_models  # noqa: F401
from app.modules.attendance import models as attendance_models  # noqa: F401
from app.modules.batches import models as batches_models  # noqa: F401
from app.modules.bookings import models as bookings_models  # noqa: F401
from app.modules.certificates import models as certificates_models  # noqa: F401
from app.modules.classes import models as classes_models  # noqa: F401
from app.modules.courses import models as courses_models  # noqa: F401
from app.modules.exams import models as exams_models  # noqa: F401
from app.modules.integrations import models as integrations_models  # noqa: F401
from app.modules.notifications import models as notifications_models  # noqa: F401
from app.modules.payments import models as payments_models  # noqa: F401
from app.modules.reviews import models as reviews_models  # noqa: F401
from app.modules.teachers import models as teachers_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401

__all__ = ["Base"]
