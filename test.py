from dotenv import load_dotenv, dotenv_values

# load_dotenv()

# config = dotenv_values(".env")
# print(config)


import os

load_dotenv()

print(os.environ.get("BOT_TOKEN"))