from flask import Blueprint

bp = Blueprint("api", __name__)

from . import properties
from . import auth
from . import agents
from . import visits
from . import payments
from . import buyer
from . import applications
from . import reports
from . import users
