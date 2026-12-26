"""Import every model so Base.metadata knows all tables.

Import order matters only in that each module's dependencies are imported first;
SQLAlchemy resolves string-based relationships once all classes are loaded.
"""

from app.models.api_key import ApiKey
from app.models.assistant import (
    AssistantChat,
    AssistantKept,
    AssistantMessage,
    AssistantNote,
    AssistantSide,
    AssistantUsage,
    MealEntry,
)
from app.models.attendance import AttendanceEvent
from app.models.banner import Banner, BannerPlace
from app.models.body import BodyMeasurement, BodyPhoto, BodyProfile, Gender
from app.models.catalog import OrderQuestion, Product, QuestionKind
from app.models.channel_identity import ChannelIdentity
from app.models.chat import ChatKind, ChatMember, ChatMessage, Conversation, FormVerdict
from app.models.check_in import WeeklyCheckIn
from app.models.class_type import ClassType
from app.models.coach_page import PageReview, PageSample, SampleStatus
from app.models.contact_link import ContactLink
from app.models.course import Course
from app.models.course_exit import CourseExit, ExitKind, ExitReason, ExitSource
from app.models.crm import (
    OPEN_LEAD_STATUSES,
    FollowUp,
    Lead,
    LeadSource,
    LeadStatus,
    LostReason,
    PersonNote,
)
from app.models.enums import (
    SESSION_CONSUMING_STATUSES,
    AttendanceStatus,
    CourseStatus,
    NotificationKind,
    NotificationStatus,
    PaymentKind,
    Platform,
    Role,
    StudentType,
)
from app.models.expense import Expense, ExpenseCategory
from app.models.group_class import BookingStatus, ClassBooking, GroupClass
from app.models.growth import Campaign, DiscountCode
from app.models.habit import Challenge, ChallengeMember, ChallengeMetric, Habit, HabitKind, HabitLog
from app.models.import_link import ImportLink
from app.models.notification import Notification
from app.models.nutrition import Food, NutritionPlan
from app.models.onboarding import Contract, ContractStatus, ContractTemplate, HealthForm
from app.models.online_payment import OnlineFor, OnlinePayment, OnlineStatus
from app.models.package import PackageAssignment, PackageItem, ProgramPackage
from app.models.payment import Payment
from app.models.payment_receipt import PaymentReceipt, ReceiptStatus
from app.models.person import Person
from app.models.plan_assignment import PlanAssignment
from app.models.plan_type import PlanType
from app.models.progress import CheckIn, ProgressAnalysis, ProgressGoal
from app.models.selling import MessageSequence, ProgramTemplate
from app.models.setting import Setting
from app.models.site_registration import OrderStatus, SiteIntent, SiteRegistration
from app.models.sms import SmsMessage, SmsStatus
from app.models.training import TrainingSession, TrainingSet
from app.models.web_session import WebCredential, WebLoginRequest, WebSession
from app.models.workout import (
    Exercise,
    ExerciseRecord,
    Workout,
    WorkoutCheck,
    WorkoutItem,
    WorkoutSection,
    WorkoutSet,
)

__all__ = [
    "ChatKind",
    "ChatMember",
    "ChatMessage",
    "Conversation",
    "FormVerdict",
    "BookingStatus",
    "ClassBooking",
    "GroupClass",
    "Challenge",
    "ChallengeMember",
    "ChallengeMetric",
    "Habit",
    "HabitKind",
    "HabitLog",
    "Contract",
    "ContractStatus",
    "ContractTemplate",
    "HealthForm",
    "TrainingSession",
    "TrainingSet",
    "ApiKey",
    "OPEN_LEAD_STATUSES",
    "OrderStatus",
    "SESSION_CONSUMING_STATUSES",
    "AssistantChat",
    "AssistantKept",
    "AssistantMessage",
    "AssistantNote",
    "AssistantSide",
    "AssistantUsage",
    "MealEntry",
    "AttendanceEvent",
    "AttendanceStatus",
    "BodyMeasurement",
    "BodyPhoto",
    "BodyProfile",
    "ChannelIdentity",
    "Campaign",
    "CheckIn",
    "WeeklyCheckIn",
    "ClassType",
    "ContactLink",
    "Course",
    "CourseExit",
    "CourseStatus",
    "DiscountCode",
    "Exercise",
    "ExerciseRecord",
    "ExitKind",
    "ExitReason",
    "ExitSource",
    "Expense",
    "ExpenseCategory",
    "FollowUp",
    "Food",
    "Gender",
    "ImportLink",
    "Lead",
    "LeadSource",
    "LeadStatus",
    "LostReason",
    "Notification",
    "NotificationKind",
    "NotificationStatus",
    "NutritionPlan",
    "OnlineFor",
    "PageReview",
    "PageSample",
    "SampleStatus",
    "MessageSequence",
    "ProgramTemplate",
    "OnlinePayment",
    "OnlineStatus",
    "PackageAssignment",
    "PackageItem",
    "Payment",
    "PaymentKind",
    "PaymentReceipt",
    "ReceiptStatus",
    "Person",
    "PersonNote",
    "PlanAssignment",
    "PlanType",
    "Platform",
    "ProgramPackage",
    "ProgressAnalysis",
    "ProgressGoal",
    "Role",
    "Setting",
    "SiteIntent",
    "SiteRegistration",
    "OrderQuestion",
    "Banner",
    "BannerPlace",
    "Product",
    "QuestionKind",
    "SmsMessage",
    "SmsStatus",
    "StudentType",
    "WebCredential",
    "WebLoginRequest",
    "WebSession",
    "Workout",
    "WorkoutCheck",
    "WorkoutItem",
    "WorkoutSection",
    "WorkoutSet",
]
