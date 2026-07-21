import paramiko
import qrcode
import io
import base64
from typing import Optional

class VPNManager:
    def __init__(self, host: str, user: str, password: str, port: int = 22):
        self.host = host
        self.user = user
        self.password = password
        self.port = port
    
    def _connect(self) -> paramiko.SSHClient:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(
            hostname=self.host,
            username=self.user,
            password=self.password,
            port=self.port,
            timeout=10
        )
        return ssh
    
    def create_client(self, username: str) -> Optional[str]:
        try:
            ssh = self._connect()
            
            stdin, stdout, stderr = ssh.exec_command(f"ls /etc/wireguard/clients/{username}.conf 2>/dev/null")
            if stdout.read().strip():
                ssh.close()
                return self.get_client_config(username)
            
            stdin, stdout, stderr = ssh.exec_command(
                f"cd /etc/wireguard && ./add_client.sh {username}"
            )
            stdout.channel.recv_exit_status()
            ssh.close()
            return self.get_client_config(username)
            
        except Exception as e:
            print(f"Ошибка создания клиента: {e}")
            return None
    
    def get_client_config(self, username: str) -> Optional[str]:
        try:
            ssh = self._connect()
            stdin, stdout, stderr = ssh.exec_command(
                f"cat /etc/wireguard/clients/{username}.conf"
            )
            config = stdout.read().decode()
            ssh.close()
            return config if config else None
        except Exception as e:
            print(f"Ошибка получения конфига: {e}")
            return None
    
    def delete_client(self, username: str) -> bool:
        try:
            ssh = self._connect()
            stdin, stdout, stderr = ssh.exec_command(
                f"cd /etc/wireguard && ./del_client.sh {username}"
            )
            stdout.channel.recv_exit_status()
            ssh.close()
            return True
        except Exception:
            return False
    
    @staticmethod
    def generate_qr_code(config: str) -> str:
        qr = qrcode.make(config)
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        buffer.seek(0)
        return base64.b64encode(buffer.read()).decode()