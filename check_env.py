import os
from dotenv import dotenv_values

env_dict = dotenv_values('config/.env')

vars_to_check = [
    'CHANNEL_ID',
    'CHANNEL_INDIA_ID', 
    'CHANNEL_FOREIGN_ID',
    'CHANNEL_AI_ID',
    'CHANNEL_ACTION_ID',
    'CHANNEL_RESUME_ID'
]

print("ENV VAR STATUS:")
for var in vars_to_check:
    val = env_dict.get(var)
    loaded = "YES" if var in env_dict else "NO"
    empty = "YES" if (val is None or str(val).strip() == '') else "NO"
    print(f"Variable: {var}")
    print(f"Loaded? {loaded}")
    print(f"Empty? {empty}")
    print("---")
