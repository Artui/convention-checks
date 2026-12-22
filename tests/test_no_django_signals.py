from __future__ import annotations

import pytest

from convention_checks.no_django_signals import no_django_signals
from tests.conftest import Report

MODULES = [
    "django.dispatch",
    "django.db.models.signals",
    "django.core.signals",
    "django.contrib.auth.signals",
    "django.test.signals",
    "django.db.backends.signals",
]


@pytest.mark.parametrize("module", MODULES)
@pytest.mark.parametrize(
    "form",
    [
        "import {module}",
        "import {module} as s",
        "from {module} import thing",
        "from {module} import *",
        "from {parent} import {last}",
        "from {parent} import {last} as s",
        "def late():\n    from {module} import thing",
        "import importlib\nimportlib.import_module('{module}')",
        "__import__('{module}')",
        "from {top} import {second} as bound\nbound{tail}.connect",
        "import django\n{module}.thing",
    ],
)
def test_every_way_in_is_reported(report: Report, module: str, form: str) -> None:
    parent, _, last = module.rpartition(".")
    top, second, *tail = module.split(".")
    source = form.format(
        module=module,
        parent=parent,
        last=last,
        top=top,
        second=second,
        tail="".join(f".{part}" for part in tail),
    )
    lines = report(no_django_signals, {"shop/save.py": source + "\n"})
    assert f"uses {module}" in lines[0]
    assert "on the write path instead" in lines[0]
    assert "--exempt=shop/save.py" in lines[0]


@pytest.mark.parametrize(
    "source",
    [
        "from django.db import models\nmodels.signals.post_save.connect(f)",
        "from django.db import models as m\nm.signals.post_save.connect(f)",
        "import django.db.models\ndjango.db.models.signals.post_save.connect(f)",
        "import django.db.models as m\nm.signals.post_save.connect(f)",
        "from django.dispatch.dispatcher import Signal",
        "from django.contrib.auth import user_logged_in",
        "from django.contrib.auth import user_logged_out",
        "from django.contrib.auth import user_login_failed",
        "import_string('django.db.models.signals.post_save')",
    ],
)
def test_a_signal_reached_through_another_module(report: Report, source: str) -> None:
    lines = report(no_django_signals, {"a.py": source})
    assert [line.split(":")[1] for line in lines] == [str(len(source.splitlines()))]


@pytest.mark.parametrize(
    ("source", "name"),
    [
        (
            "from django.utils.autoreload import file_changed",
            "django.utils.autoreload.file_changed",
        ),
        (
            "from django.utils import autoreload\nautoreload.autoreload_started.connect(f)",
            "django.utils.autoreload.autoreload_started",
        ),
        (
            "from django.db.models.base import class_prepared",
            "django.db.models.base.class_prepared",
        ),
        ("from django.db.models.base import pre_init", "django.db.models.base.pre_init"),
        ("from django.db.models.base import post_init", "django.db.models.base.post_init"),
        ("from django.db.models.base import pre_save", "django.db.models.base.pre_save"),
        ("from django.db.models.base import post_save", "django.db.models.base.post_save"),
        (
            "from django.db import models\ndef f():\n    from pydantic_ai import models\n"
            "models.signals.post_save.connect(f)",
            "django.db.models.signals",
        ),
        (
            "from pydantic_ai import models\ndef f():\n    from django.db import models\n"
            "    models.signals.post_save.connect(f)",
            "django.db.models.signals",
        ),
        (
            "from django.db.models import *\nsignals.post_save.connect(f)",
            "django.db.models.signals.post_save",
        ),
        ("from django.db.models import *\nconnect(signals)", "django.db.models.signals"),
        (
            "from django.db.models import *\ndef f(signals): return signals",
            "django.db.models.signals",
        ),
        (
            "from django.contrib.auth import *\nuser_logged_in.connect(f)",
            "django.contrib.auth.user_logged_in",
        ),
        ("from django.utils.autoreload import *\nf(file_changed)", "django.utils.autoreload"),
        ("__import__('django').db.models.signals", "django.db.models.signals"),
        ("__import__('django.db.models').db.models.signals", "django.db.models.signals"),
        (
            "__import__('django.db.models', fromlist=['signals']).signals",
            "django.db.models.signals",
        ),
        (
            "__import__('django.db', None, None, ['models']).models.signals",
            "django.db.models.signals",
        ),
        ("import_module(name='django.dispatch')", "django.dispatch"),
        ("__import__(name='django.dispatch')", "django.dispatch"),
        ("import_string(dotted_path='django.core.signals')", "django.core.signals"),
        ("import_module('.signals', 'django.db.models')", "django.db.models.signals"),
        ("import_module('..signals', package='django.db.models.base')", "django.db.models.signals"),
        ("import_module(name='.dispatch', package='django')", "django.dispatch"),
        ("import_module('.', 'django.dispatch')", "django.dispatch"),
        ("import_module('django.db.models').signals", "django.db.models.signals"),
        (
            "importlib.import_module('django.db.models').signals.post_save",
            "django.db.models.signals",
        ),
        (
            "import_string('django.db.models').signals.post_save",
            "django.db.models.signals",
        ),
        (
            "from importlib import import_module as load\nload('django.dispatch')",
            "django.dispatch",
        ),
        (
            "from importlib import import_module as load\nload('django.db.models').signals",
            "django.db.models.signals",
        ),
        (
            "from django.utils.module_loading import import_string as load\n"
            "load('django.core.signals.setting_changed')",
            "django.core.signals",
        ),
    ],
)
def test_a_form_that_hides_the_name(report: Report, source: str, name: str) -> None:
    lines = report(no_django_signals, {"a.py": source})
    assert [line.split(":")[1] for line in lines] == [str(len(source.splitlines()))]
    assert f"uses {name}" in lines[0]


@pytest.mark.parametrize(
    "source",
    [
        "getattr(models, 'signals')",
        "from django.db import models\ngetattr(models, 'signals').post_save.connect(f)",
        "from django.db import models\nm = models\nm.signals.post_save.connect(f)",
        "m = import_module('django.db.models')\nm.signals.post_save.connect(f)",
    ],
)
def test_what_is_not_followed(report: Report, source: str) -> None:
    assert report(no_django_signals, {"a.py": source}) == []


def test_each_line_is_reported_once_in_order(report: Report) -> None:
    source = (
        "def late():\n"
        "    from django.dispatch import Signal, receiver\n"
        "from django.db.models import signals\n"
        "signals.post_save.connect(late)\n"
    )
    lines = report(no_django_signals, {"a.py": source})
    assert [line.split(":")[1] for line in lines] == ["2", "3"]


@pytest.mark.parametrize(
    "source",
    [
        "from celery import signals\nsignals.task_prerun.connect(f)",
        "from celery.signals import task_prerun",
        "from django_domain_events import receiver\n@receiver(Event)\ndef f(): ...",
        "from shop.signals import paid",
        "from . import signals",
        "from .dispatch import receiver",
        "from .django.dispatch import receiver",
        "other().django.dispatch",
        "from django.db import models\nmodels.Model.objects",
        "import django.dispatchers",
        "from django.contrib.auth import get_user_model",
        "signals.post_save\nother().signals",
        "import_module(name)\nimport_module()\nload('django.dispatch')\nload[0]('django.dispatch')",
        "NAME = 'django.dispatch'",
        "from django.utils import autoreload\nautoreload.run_with_reloader(f)",
        "from django.db.models.base import Model",
        "import_module('.signals', 'shop')\nimport_module('.signals', __package__)",
        "import_module('.signals')\nimport_string('.signals', 'django.db.models')",
        "__import__('django.db.models').signals",
        "__import__('shop').db.models.signals",
        "from django.db.models import *\nModel.objects\nsignals = []",
        "from shop.models import *\nsignals.paid",
        "from . import *\nsignals.paid",
        "from django.db import *\nfrom shop import models\nmodels.signals",
        "from django.test import *\nfrom shop import signals\nsignals.paid",
        "__import__('django.db.models', None, None).signals",
        "from shop.loader import load\nload('django.dispatch')",
        "from django.db import models\nmodels[0].signals",
        "import_module('..django.dispatch', __package__)",
    ],
)
def test_what_is_not_a_django_signal(report: Report, source: str) -> None:
    assert report(no_django_signals, {"a.py": source}) == []


def test_an_exempt_file_passes(report: Report) -> None:
    files = {"list_signals.py": "from django.dispatch import Signal\n"}
    assert report(no_django_signals, files, "--exempt=list_signals.py", "list_signals.py") == []
