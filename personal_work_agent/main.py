import argparse
import os
from getpass import getpass
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'webconfig.settings')
import django
django.setup()
from django.contrib.auth import authenticate
from agent.core import PersonalAgent
from config import MODEL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--username')
    parser.add_argument('--legacy', action='store_true', help='Trusted single-user legacy mode; requires ALLOW_LEGACY_CLI=1.')
    args = parser.parse_args()
    if args.legacy:
        agent = PersonalAgent(legacy=True)
        print('LEGACY: sử dụng dữ liệu dùng chung; chỉ dành cho vận hành viên tin cậy.')
    else:
        username = args.username or input('Tài khoản: ').strip()
        password = getpass('Mật khẩu: ')
        token = getpass('Mã MFA (Enter nếu tài khoản không yêu cầu): ')
        user = authenticate(username=username, password=password, otp_token=token)
        if user is None:
            print('Đăng nhập không thành công.')
            return 1
        agent = PersonalAgent(user=user)
    print(f'PERSONAL WORK AGENT | {MODEL}\nGõ exit để thoát')
    while True:
        question = input('\nBạn: ').strip()
        if question.lower() in ('exit', 'quit'):
            return 0
        if question:
            try:
                print('\nAgent:', agent.chat(question))
            except Exception:
                print('Trợ lý AI hiện chưa sẵn sàng; liên hệ quản trị viên.')


if __name__ == '__main__':
    raise SystemExit(main())
