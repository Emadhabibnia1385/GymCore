"""Key-value application settings editable from the in-bot admin panel.

Everything variable (messages, card number, thresholds, owner contacts) lives
here so normal content updates never require a code change.
"""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


# --- Well-known setting keys (seeded on startup) ---
KEY_GYM_NAME = "gym_name"
KEY_COACH_NAME = "coach_display_name"
KEY_CARD_NUMBER = "card_number"
KEY_MAIN_INTRO = "main_intro_message"  # /start greeting
KEY_REGISTER_CONTACT_TEXT = "registration_contact_message"  # «ثبت‌نام در کلاس‌ها»
KEY_PLAN_ORDER_TEXT = "plan_order_message"  # «سفارش برنامه»
KEY_CONTACT_INTRO = "contact_intro_message"  # «راه‌های ارتباطی ما»
KEY_SIGNUP_URL = "signup_url"
KEY_DEFAULT_ALLOWED_ABSENCE = "default_allowed_absence"
KEY_LOW_SESSION_THRESHOLD = "low_session_threshold"
KEY_NOTIFY_ON_ATTENDANCE = "notify_on_attendance"
KEY_SITE_TITLE = "site_title"  # the web panel's browser-tab title
KEY_BRAND_VERSION = "brand_version"  # bumped when a logo changes, so browsers refetch it
KEY_WEB_REGISTRATION = "web_registration_open"  # may a student sign up on the web panel
KEY_FOLLOW_FOODS = "food_library_follow"  # add what the public food library adds
KEY_FOOD_LIBRARY = "food_library"  # «last food read:day it was looked at»; not edited by hand
KEY_ORDER_TITLE = "order_title"  # the fixed words beside the pictures of the order page
KEY_ORDER_TEXT = "order_text"
KEY_ACCENT = "accent_color"  # «#rrggbb»; empty is the product's lime
KEY_LOGIN_TITLE = "login_title"  # the words on the sign-in page; empty shows the panel's own
KEY_LOGIN_TEXT = "login_text"
KEY_HIDDEN_SECTIONS = "hidden_sections"  # pages the coach took out of the student's menu
KEY_PUBLIC_CONTACTS = "public_contacts"  # JSON [{kind, title, url}]; missing: the bots' links
KEY_SLOGAN = "slogan"  # one line beside the name: the head of a PDF and the sign-in page
KEY_PDF_BACK = "pdf_background"  # JSON {kind, text, strength}: what is faint behind a PDF
KEY_NUTRITION_RULES = "nutrition_rules"  # JSON; the coach's own calorie formula and limits
KEY_SITE_KEY = "site_key_hash"  # SHA-256 of the key a website sends its forms with
KEY_CHECKIN_DAYS = "check_in_days"  # days between two monthly reports
KEY_CHECKIN_REMIND = "check_in_remind"  # ask students for it in the bots; off until turned on
KEY_COURSE_END_MESSAGE = "course_end_message"  # sent when a course's last session is recorded
KEY_SETUP_HIDDEN = "setup_guide_hidden"  # the coach closed the getting-started list
KEY_NET_GOAL = "monthly_net_goal"  # Toman the coach wants left each month; empty: none set
KEY_INFLATION = "yearly_inflation"  # percent, for the price advice; empty: not used
KEY_AI_PROVIDER = "ai_provider"  # anthropic | openai (any service that speaks its API)
KEY_AI_KEY = "ai_key"  # encrypted with SECRET_KEY (services/ai.py); never shown again
KEY_AI_MODEL = "ai_model"  # empty: the provider's default here
KEY_AI_STUDENT_MODEL = "ai_student_model"  # the students' assistant, usually a smaller one
KEY_AI_BASE_URL = "ai_base_url"  # empty: the provider's own address
KEY_GEMINI_KEY = "gemini_key"  # sealed (services/hearing.py); turns voices into text
KEY_ASSISTANT_NAME = "assistant_name"  # empty: «دستیار» and the gym's name
KEY_ASSISTANT_RULES = "assistant_rules"  # the coach's own words to the assistant
KEY_ASSISTANT_STUDENTS = "assistant_students"  # may students talk to it
KEY_ASSISTANT_DAILY = "assistant_daily"  # questions a student may ask in a day
KEY_ASSISTANT_MONTHLY = "assistant_monthly"  # and all students together in 30 days
KEY_NET_GOAL = "monthly_net_goal"  # Toman the coach wants left each month; empty: none set
KEY_INFLATION = "yearly_inflation"  # percent, for the price advice; empty: not used
KEY_SETUP_HIDDEN = "setup_guide_hidden"  # the coach closed the getting-started list
KEY_GATEWAY = "gateway"  # zarinpal | zibal; empty: no online payment
KEY_GATEWAY_CODE = "gateway_code"  # the merchant code, sealed (core/secret_box.py)
KEY_GATEWAY_ON = "gateway_on"  # may students pay with it
KEY_SMS_PROVIDER = "sms_provider"  # kavenegar | smsir; empty: no SMS
KEY_SMS_KEY = "sms_key"  # the panel's API key, sealed
KEY_SMS_LINE = "sms_line"  # the number messages leave from
KEY_SMS_ON = "sms_on"  # write to students who have no bot
KEY_SMS_DAILY = "sms_daily"  # messages in one day, so a mistake cannot empty the panel
KEY_COACH_PAGE = "coach_page"  # JSON; the public page's words (services/coach_page.py)
KEY_COACH_PAGE_ON = "coach_page_on"  # may strangers open it
KEY_REFERRAL_ON = "referral_on"  # students may invite friends with a code of their own
KEY_REFERRAL_FRIEND = "referral_friend_percent"  # off the friend's first order
KEY_REFERRAL_REWARD = "referral_reward_percent"  # the referrer's one-time code; 0 gives none
KEY_CHECKIN_ON = "checkin_on"  # the weekly check-in, for students and its reminder
KEY_CHECKIN_DAY = "checkin_day"  # the day it is asked for: شنبه is 0
KEY_QUIET_DAYS = "quiet_days"  # days without a sign of a student before they are at risk
KEY_SALES_GOAL = "sales_goal"  # Toman to take in each Jalali month; 0 is no goal
KEY_CHAT_ON = "chat_on"  # the conversations between the coach and the athletes
KEY_HABITS_ON = "habits_on"  # daily habits and challenges in the athletes' menu
KEY_DOOR_SECRET = "door_secret"  # what the check-in codes are worked out from; never shown
