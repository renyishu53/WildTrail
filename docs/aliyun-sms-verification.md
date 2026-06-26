# 阿里云号码认证短信验证码接入说明

## 1. 安装依赖

在后端虚拟环境中安装项目依赖：

```bash
pip install -r requirements.txt
```

新增依赖包括：

- `alibabacloud-dypnsapi20170525`
- `alibabacloud-tea-openapi`
- `alibabacloud-tea-util`

## 2. 配置环境变量

开发环境配置文件为项目根目录 `.env.dev`。请填写真实阿里云参数：

```env
ALIYUN_ACCESS_KEY_ID=你的AccessKeyID
ALIYUN_ACCESS_KEY_SECRET=你的AccessKeySecret
ALIYUN_DYPNS_ENDPOINT=dypnsapi.aliyuncs.com
ALIYUN_SMS_SIGN_NAME=云渚科技验证平台
ALIYUN_SMS_TEMPLATE_CODE=100001
ALIYUN_SMS_SCHEME_NAME=
ALIYUN_SMS_MOCK=false
SMS_VERIFY_REQUIRED=true
SMS_CODE_LENGTH=6
SMS_TEMPLATE_MINUTES=5
```

注意：AccessKey 属于敏感凭据，不建议提交到代码仓库。生产环境建议使用服务器环境变量或阿里云更安全的凭据托管方式。

## 3. 后端接口

发送验证码：

```http
POST /api/auth/sms/send
Content-Type: application/json

{
  "phone": "13800000000"
}
```

校验验证码：

```http
POST /api/auth/sms/check
Content-Type: application/json

{
  "phone": "13800000000",
  "code": "[REDACTED]"
}
```

注册：

```http
POST /api/auth/register
Content-Type: application/json

{
  "username": "徒步用户",
  "password": "test123",
  "phone": "13800000000",
  "sms_code": "[REDACTED]",
  "identity": "beginner"
}
```

## 4. 本地联调建议

如果暂时不想真实发送短信，可把 `.env.dev` 中的 `ALIYUN_SMS_MOCK` 改为 `true`。后端会在控制台日志打印模拟验证码，注册流程仍会经过 Redis 冷却、验证码校验和手机号验证状态消费。

真实阿里云模式下，`SendSmsVerifyCode` 由阿里云生成验证码。模板变量必须使用：

```json
{"code":"##code##","min":"5"}
```

用户输入验证码后，后端调用 `CheckSmsVerifyCode` 让阿里云校验结果。

## 5. 运行前检查

- Redis 必须可连接，用于验证码冷却、模拟验证码和验证状态。
- 阿里云签名名称必须填写控制台“签名名称”，不是签名用途。
- 模板CODE使用控制台显示的数字代码，例如登录/注册模板 `100001`。
- 前端注册页已接入“发送验证码、校验验证码、注册并登录”完整流程。
