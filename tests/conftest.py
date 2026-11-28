import sys
from pathlib import Path
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / '01_Motor'))
SINT = RAIZ / 'tests' / 'sintetico'
ACERVO = RAIZ / 'tests' / 'acervo'
MOTOR = RAIZ / '01_Motor' / 'motor_nbr14653.py'


@pytest.fixture
def m():
    import motor_nbr14653
    return motor_nbr14653


@pytest.fixture
def cfg_sint():
    import json
    return json.loads((SINT / 'config.json').read_text(encoding='utf-8'))
