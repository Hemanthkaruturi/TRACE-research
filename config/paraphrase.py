from config.teachers import TEACHERS, HostedTeacher

# The rewriter and checker come from the licence-checked teacher set (RFC-0003 §4).
REWRITER: HostedTeacher = TEACHERS[3]
CHECKER: HostedTeacher = TEACHERS[2]
PARAPHRASE_BUDGET_USD = 2.0
REVIEW_SAMPLE = 40
REWRITE_TOKENS = 200
CHECK_TOKENS = 60
