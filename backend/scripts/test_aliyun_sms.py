from services.sms_service import send_register_code
from config import settings


if __name__ == "__main__":
    phone = input("请输入测试手机号：").strip()
    print("当前短信配置：")
    print(f"  endpoint      = {settings.ALIYUN_DYPNS_ENDPOINT}")
    print(f"  sign_name     = {settings.ALIYUN_SMS_SIGN_NAME or '未配置'}")
    print(f"  template_code = {settings.ALIYUN_SMS_TEMPLATE_CODE or '未配置'}")
    print(f"  scheme_name   = {settings.ALIYUN_SMS_SCHEME_NAME or '未配置'}")
    print(f"  mock          = {settings.ALIYUN_SMS_MOCK}")
    result = send_register_code(phone)
    print("发送结果：", result)
