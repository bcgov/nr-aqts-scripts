import os
import sys
from datetime import datetime
import re
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
# local python functions
load_dotenv()
root_path = os.getenv('ROOT_PATH')


date_list = []
date = datetime.now()
for i in range(3):
    date_list.append((date - relativedelta(months=2-i)).strftime('%m') + "_" + (date - relativedelta(months=2-i)).strftime('%Y') + '.txt')
print(date_list)

for _file in os.listdir(root_path + 'AQ_Logs'):
    if _file[-11:] not in date_list:
        os.remove(root_path + 'AQ_Logs' + '\\' + _file)