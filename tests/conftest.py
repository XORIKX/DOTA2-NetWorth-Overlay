import os
import tempfile

# тесты не должны трогать ваши настоящие настройки
os.environ["OVERLAY_HOME"] = tempfile.mkdtemp(prefix="overlay-test-")
