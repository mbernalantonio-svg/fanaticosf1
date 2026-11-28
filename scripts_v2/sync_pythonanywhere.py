"""
sync_pythonanywhere.py - Aciona o recalculo no PythonAnywhere via API.
NAO substitui o banco — apenas aciona o recalculo remoto.
O banco do PythonAnywhere e gerenciado localmente por ele mesmo.
"""

import os
import requests

API_URL = os.environ.get("API_URL", "https://mbernalantonio.pythonanywhere.com")
API_KEY = os.environ.get("API_KEY", "f1bolao2027secretkey")

def acionar_recalculo():
    print(f"🔄 Acionando recálculo no PythonAnywhere ({API_URL})...")
    headers = {
        "X-API-Key": API_KEY,
        "Content-Type": "application/json"
    }
    try:
        resp = requests.post(
            f"{API_URL}/api/admin/recalcular",
            headers=headers,
            json={"temporada_id": 1},
            timeout=120
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("sucesso"):
                print(f"  ✅ Sucesso: {data.get('mensagem', 'Recalculo concluido')}")
                return True
            else:
                print(f"  ❌ Falha: {data.get('erro', 'Erro desconhecido')}")
                return False
        else:
            print(f"  ❌ HTTP {resp.status_code}: {resp.text[:200]}")
            return False
    except Exception as e:
        print(f"  ❌ Erro de conexao: {e}")
        return False

if __name__ == "__main__":
    ok = acionar_recalculo()
    if not ok:
        print("❌ Recalculo falhou. Verifique os logs do PythonAnywhere.")
        exit(1)
    print("✅ Recalculo concluido com sucesso!")
