import aiohttp
import json
from typing import Optional, Dict
from datetime import datetime

class PlategaClient:
    def __init__(self, merchant_id: str, secret: str):
        self.merchant_id = merchant_id
        self.secret = secret
        self.api_url = "https://api.platega.io/v1"
    
    async def create_payment(
        self,
        amount: float,
        description: str,
        user_id: int,
        return_url: str = None
    ) -> Optional[str]:
        try:
            async with aiohttp.ClientSession() as session:
                payload = {
                    "merchant_id": self.merchant_id,
                    "amount": amount,
                    "currency": "RUB",
                    "description": description,
                    "order_id": f"order_{user_id}_{int(datetime.now().timestamp())}",
                    "return_url": return_url or "https://t.me/MAUEPulseBot",
                    "payment_methods": ["sbp"]
                }
                
                headers = {
                    "Authorization": f"Bearer {self.secret}",
                    "Content-Type": "application/json"
                }
                
                async with session.post(
                    f"{self.api_url}/transactions",
                    json=payload,
                    headers=headers
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("redirect_url")
                    return None
        except Exception as e:
            print(f"Ошибка создания платежа: {e}")
            return None
    
    async def check_payment(self, transaction_id: str) -> Dict:
        try:
            async with aiohttp.ClientSession() as session:
                headers = {
                    "Authorization": f"Bearer {self.secret}"
                }
                async with session.get(
                    f"{self.api_url}/transactions/{transaction_id}",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    return {"status": "error"}
        except Exception as e:
            print(f"Ошибка проверки платежа: {e}")
            return {"status": "error"}