"""
支付宝沙箱支付服务（alipay-sdk-python）
"""
import logging
from pathlib import Path
from config import BASE_DIR, settings

logger = logging.getLogger(__name__)


def _normalize_private_key(private_key: str) -> str:
    try:
        import rsa
        rsa.PrivateKey.load_pkcs1(private_key.encode("utf-8"), format="PEM")
        return private_key
    except Exception:
        pass

    from cryptography.hazmat.primitives import serialization

    candidates = [
        private_key,
        private_key
        .replace("BEGIN RSA PRIVATE KEY", "BEGIN PRIVATE KEY")
        .replace("END RSA PRIVATE KEY", "END PRIVATE KEY"),
    ]
    last_error = None
    for candidate in candidates:
        try:
            key = serialization.load_pem_private_key(candidate.encode("utf-8"), password=None)
            return key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            ).decode("utf-8").strip()
        except Exception as exc:
            last_error = exc

    raise ValueError(f"支付宝应用私钥格式错误，无法解析: {last_error}")


def _get_alipay_client():
    """获取支付宝客户端实例"""
    from alipay.aop.api.AlipayClientConfig import AlipayClientConfig
    from alipay.aop.api.DefaultAlipayClient import DefaultAlipayClient

    config = AlipayClientConfig(sandbox_debug=settings.DEBUG)
    config.server_url = settings.ALIPAY_GATEWAY
    config.app_id = settings.ALIPAY_APP_ID
    config.sign_type = "RSA2"
    config.charset = "utf-8"
    config.format = "json"

    # 从文件读取密钥（支持相对路径和绝对路径）
    private_key_path = Path(settings.ALIPAY_PRIVATE_KEY_PATH)
    if not private_key_path.is_absolute():
        private_key_path = Path(__file__).parent.parent / private_key_path

    public_key_path = Path(settings.ALIPAY_PUBLIC_KEY_PATH)
    if not public_key_path.is_absolute():
        public_key_path = BASE_DIR / public_key_path

    if not private_key_path.exists():
        raise FileNotFoundError(f"应用私钥文件不存在: {private_key_path}")
    if not public_key_path.exists():
        raise FileNotFoundError(f"支付宝公钥文件不存在: {public_key_path}")

    with open(private_key_path, "r") as f:
        config.app_private_key = _normalize_private_key(f.read().strip())
    with open(public_key_path, "r") as f:
        config.alipay_public_key = f.read().strip()

    logger.info(f"支付宝客户端初始化成功, APP_ID={settings.ALIPAY_APP_ID}")
    return DefaultAlipayClient(alipay_client_config=config)


def create_payment(order_id: str, total_amount: float, subject: str = "山野智行订单") -> str:
    """
    生成支付宝页面支付链接
    返回完整的支付URL
    """
    from alipay.aop.api.domain.AlipayTradePagePayModel import AlipayTradePagePayModel
    from alipay.aop.api.request.AlipayTradePagePayRequest import AlipayTradePagePayRequest

    client = _get_alipay_client()

    # 构造业务模型
    model = AlipayTradePagePayModel()
    model.out_trade_no = order_id
    model.total_amount = str(round(total_amount, 2))
    model.subject = subject
    model.product_code = "FAST_INSTANT_TRADE_PAY"

    # 构造请求，传入 notify_url 和 return_url（直接赋值属性）
    req = AlipayTradePagePayRequest(biz_model=model)
    req.notify_url = settings.ALIPAY_NOTIFY_URL
    req.return_url = settings.ALIPAY_RETURN_URL

    return client.page_execute(req, http_method="GET")


def verify_callback(data: dict) -> bool:
    """
    验证支付宝异步回调签名
    """
    from alipay.aop.api.util.SignatureUtils import verify_with_rsa

    sign = data.pop("sign", "")
    data.pop("sign_type", "")

    # 读取支付宝公钥
    public_key = settings.ALIPAY_PUBLIC_KEY_PATH
    public_key_path = Path(public_key)
    if not public_key_path.is_absolute():
        public_key_path = BASE_DIR / public_key_path
    if public_key_path.exists():
        with open(public_key_path, "r") as f:
            public_key = f.read()

    # 构建待签名字符串
    sorted_keys = sorted(data.keys())
    sign_content = "&".join([f"{k}={data[k]}" for k in sorted_keys if data[k]])

    try:
        return verify_with_rsa(public_key, sign_content.encode("utf-8"), sign)
    except (ValueError, UnicodeError, AttributeError) as e:
        logger.warning(f"支付宝回调验签异常: {e}")
        return False
