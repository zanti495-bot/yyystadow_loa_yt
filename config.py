# config.py
import logging

TOKEN = "8189833550:AAHSlbGOdEqX8JaSkvA7L7i8pgiLbH3vyYI"
ADMIN_ID = 7656060949
DB_FILE = "bot_database.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

YDL_OPTS = {
    'format': 'bv*[ext=mp4][vcodec^=avc1]+ba[ext=m4a]/b[ext=mp4]/best[ext=mp4]/best',
    'merge_output_format': 'mp4',
    'outtmpl': '%(id)s.%(ext)s',
    'quiet': True,
    'no_warnings': True,
    'continuedl': True,
    'retries': 30,
    'fragment_retries': 30,
    'http_chunk_size': 10485760,
    'nocheckcertificate': True,
    'js_runtimes': {'deno': {'path': None}},
}