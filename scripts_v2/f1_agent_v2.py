"""
f1_agent_v2.py — Coleta resultados F1 e sincroniza com PythonAnywhere
Roda no GitHub Actions (sem restricao de proxy).
Fontes:
  - Jolpi.ca (Ergast): corrida, grid, volta rapida, standings, calendario
  - F1.com scraping: piloto do dia
Destino:
  - API do PythonAnywhere via /api/sync/resultado, /api/sync/standings e /api/sync/sessoes
"""

import os
import re
import sys
import unicodedata
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta

# ── Configuracao ──────────────────────────────────────────────────────────────
API_URL   = os.environ.get("API_URL",  "https://mbernalantonio.pythonanywhere.com")
API_KEY   = os.environ.get("API_KEY",  "f1bolao2027secretkey")
TEMPORADA = 2026

HEADERS_SCRAPING = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

HEADERS_API = {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY
}

# ── Normalizacao ──────────────────────────────────────────────────────────────
PILOTOS_NORM = {
    "andrea kimi antonelli": "Kimi Antonelli",
    "kimi antonelli":        "Kimi Antonelli",
    "sergio perez":          "Sergio Perez",
    "sergio pérez":          "Sergio Perez",
    "nico hulkenberg":       "Nico Hulkenberg",
    "nico hülkenberg":       "Nico Hulkenberg",
    "carlos sainz jr":       "Carlos Sainz",
    "carlos sainz jr.":      "Carlos Sainz",
    "carlos sainz":          "Carlos Sainz",
    "guanyu zhou":           "Zhou Guanyu",
    "zhou guanyu":           "Zhou Guanyu",
    "alexander albon":       "Alex Albon",
    "alex albon":            "Alex Albon",
    "esteban ocon":          "Esteban Ocon",
    "rafael camara":         "Rafael Camara",
    "rafael câmara":         "Rafael Camara",
    "max verstappen":        "Max Verstappen",
    "lando norris":          "Lando Norris",
    "charles leclerc":       "Charles Leclerc",
    "lewis hamilton":        "Lewis Hamilton",
    "george russell":        "George Russell",
    "oscar piastri":         "Oscar Piastri",
    "fernando alonso":       "Fernando Alonso",
    "lance stroll":          "Lance Stroll",
    "yuki tsunoda":          "Yuki Tsunoda",
    "liam lawson":           "Liam Lawson",
    "isack hadjar":          "Isack Hadjar",
    "gabriel bortoleto":     "Gabriel Bortoleto",
    "oliver bearman":        "Oliver Bearman",
    "jack doohan":           "Jack Doohan",
    "valtteri bottas":       "Valtteri Bottas",
    "franco colapinto":      "Franco Colapinto",
    "pierre gasly":          "Pierre Gasly",
}

EQUIPES_NORM = {
    "mercedes":          "Mercedes",
    "ferrari":           "Ferrari",
    "red bull":          "Red Bull",
    "red bull racing":   "Red Bull",
    "mclaren":           "McLaren",
    "rb f1 team":        "Racing Bulls",
    "racing bulls":      "Racing Bulls",
    "alpine f1 team":    "Alpine",
    "alpine":            "Alpine",
    "haas f1 team":      "Haas",
    "haas":              "Haas",
    "audi":              "Audi",
    "williams":          "Williams",
    "aston martin":      "Aston Martin",
    "cadillac":          "Cadillac",
    "kick sauber":       "Sauber",
    "sauber":            "Sauber",
}

MAPA_ETAPAS = {
    "australian":    "Australia",
    "chinese":       "China",
    "japanese":      "Japao",
    "miami":         "Miami",
    "canadian":      "Canada",
    "monaco":        "Monaco",
    "barcelona":     "Barcelona",
    "spanish":       "Espanha",
    "austrian":      "Austria",
    "british":       "Inglaterra",
    "belgian":       "Belgica",
    "hungarian":     "Hungria",
    "dutch":         "Holanda",
    "italian":       "Italia",
    "azerbaijan":    "Azerbaijao",
    "bahrain":       "Bahrein",
    "singapore":     "Singapura",
    "united states": "Estados Unidos",
    "mexico city":   "Mexico",
    "são paulo":     "Brasil",
    "sao paulo":     "Brasil",
    "las vegas":     "Las Vegas",
    "qatar":         "Catar",
    "abu dhabi":     "Abu Dhabi",
}

def normalizar(texto):
    if not texto: return ""
    t = str(texto).lower().strip()
    t = unicodedata.normalize('NFKD', t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r'[^a-z0-9\s]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def formatar_piloto(nome):
    if not nome: return ""
    norm = normalizar(nome)
    if norm in PILOTOS_NORM:
        return PILOTOS_NORM[norm]
    return " ".join(p.capitalize() for p in norm.split())

def formatar_equipe(equipe):
    if not equipe: return ""
    norm = normalizar(equipe)
    if norm in EQUIPES_NORM:
        return EQUIPES_NORM[norm]
    return " ".join(p.capitalize() for p in norm.split())

def limpar_piloto_scraping(raw):
    t = re.sub(r'\s+', ' ', str(raw)).strip()
    t = re.sub(r'\s+[A-Z]{3}$', '', t).strip()
    if not t or 'chevron' in t.lower() or 'dropdown' in t.lower() or len(t) < 4:
        return ""
    return formatar_piloto(t)

def normalizar_etapa(race_name):
    nome_lower = race_name.lower()
    for key, val in MAPA_ETAPAS.items():
        if key in nome_lower:
            return val
    return race_name

# ── Ergast / Jolpi.ca ─────────────────────────────────────────────────────────

def ergast_get(endpoint):
    url = f"https://api.jolpi.ca/ergast/f1/{endpoint}.json"
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  ⚠️ Ergast {endpoint}: {e}")
        return None

def get_ultima_corrida():
    data = ergast_get(f"{TEMPORADA}/results/1")
    if not data:
        return None
    races = data["MRData"]["RaceTable"]["Races"]
    if not races:
        return None
    ultima = races[-1]
    return {
        "round":    int(ultima["round"]),
        "raceName": ultima["raceName"],
        "date":     ultima["date"],
    }

def get_race_results(round_num):
    data = ergast_get(f"{TEMPORADA}/{round_num}/results")
    if not data:
        return {}, ""
    races = data["MRData"]["RaceTable"]["Races"]
    if not races:
        return {}, ""
    resultados = {}
    vr = ""
    for item in races[0].get("Results", []):
        pos = item.get("position")
        driver = formatar_piloto(f"{item['Driver']['givenName']} {item['Driver']['familyName']}")
        if pos and int(pos) <= 10:
            resultados[f"corrida_p{pos}"] = driver
        fl = item.get("FastestLap", {})
        if fl.get("rank") == "1":
            vr = driver
    return resultados, vr

def get_starting_grid(round_num):
    data = ergast_get(f"{TEMPORADA}/{round_num}/qualifying")
    if not data:
        return {}
    races = data["MRData"]["RaceTable"]["Races"]
    if not races:
        return {}
    grid = {}
    for item in races[0].get("QualifyingResults", []):
        pos = item.get("position")
        driver = formatar_piloto(f"{item['Driver']['givenName']} {item['Driver']['familyName']}")
        if pos == "1": grid["grid_p1"] = driver
        elif pos == "2": grid["grid_p2"] = driver
        elif pos == "3": grid["grid_p3"] = driver
    return grid

def get_zebra(round_num, campeao_anterior="Lando Norris"):
    round_ant = round_num - 1
    if round_ant == 0:
        return campeao_anterior
    data = ergast_get(f"{TEMPORADA}/{round_ant}/driverStandings")
    if not data:
        return ""
    lists = data["MRData"]["StandingsTable"]["StandingsLists"]
    if not lists:
        return ""
    lider = lists[0]["DriverStandings"][0]["Driver"]
    return formatar_piloto(f"{lider['givenName']} {lider['familyName']}")

def get_standings():
    pilotos = []
    construtores = []
    data_p = ergast_get(f"{TEMPORADA}/driverStandings")
    if data_p:
        lists = data_p["MRData"]["StandingsTable"]["StandingsLists"]
        if lists:
            for s in lists[0]["DriverStandings"]:
                d = s["Driver"]
                eq = s["Constructors"][0]["name"] if s.get("Constructors") else ""
                pilotos.append({
                    "pos":    int(s["position"]),
                    "nome":   formatar_piloto(f"{d['givenName']} {d['familyName']}"),
                    "equipe": formatar_equipe(eq),
                    "pts":    float(s["points"])
                })
    data_c = ergast_get(f"{TEMPORADA}/constructorStandings")
    if data_c:
        lists = data_c["MRData"]["StandingsTable"]["StandingsLists"]
        if lists:
            for s in lists[0]["ConstructorStandings"]:
                construtores.append({
                    "pos":    int(s["position"]),
                    "equipe": formatar_equipe(s["Constructor"]["name"]),
                    "pts":    float(s["points"])
                })
    return pilotos, construtores

def get_calendario_futuro():
    """
    Busca o calendario completo da temporada no Ergast e retorna
    as sessoes futuras com horarios oficiais convertidos para BRT.
    """
    print("📅 Buscando calendário oficial via Ergast...")
    data = ergast_get(f"{TEMPORADA}")
    if not data:
        return []

    races = data["MRData"]["RaceTable"]["Races"]
    TZ_UTC = timezone.utc
    TZ_BRT = timezone(timedelta(hours=-3))

    def utc_para_brt(data_str, hora_str):
        try:
            if not hora_str:
                hora_str = "12:00:00Z"
            dt_str = f"{data_str}T{hora_str.rstrip('Z')}+00:00"
            dt_utc = datetime.fromisoformat(dt_str)
            dt_brt = dt_utc.astimezone(TZ_BRT)
            return dt_brt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            print(f"  ⚠️ Erro ao converter horário: {e}")
            return f"{data_str} 12:00:00"

    agora_utc = datetime.now(TZ_UTC)
    sessoes = []

    for race in races:
        race_name  = race.get("raceName", "")
        etapa_nome = normalizar_etapa(race_name)
        race_date  = race.get("date", "")
        race_time  = race.get("time", "")

        # Verifica se a corrida ainda nao ocorreu
        try:
            dt_corrida = datetime.fromisoformat(
                f"{race_date}T{race_time.rstrip('Z')}+00:00"
            )
            if dt_corrida < agora_utc:
                continue
        except Exception:
            pass

        # Classificacao
        quali = race.get("Qualifying", {})
        if quali.get("date"):
            sessoes.append({
                "etapa":  etapa_nome,
                "sessao": "classificacao",
                "inicio": utc_para_brt(quali["date"], quali.get("time", ""))
            })

        # Corrida
        if race_date:
            sessoes.append({
                "etapa":  etapa_nome,
                "sessao": "corrida",
                "inicio": utc_para_brt(race_date, race_time)
            })

    print(f"  ✅ {len(sessoes)} sessoes futuras encontradas")
    return sessoes

def sincronizar_sessoes(sessoes):
    if not sessoes:
        print("  ⚠️ Nenhuma sessao para sincronizar")
        return False
    resp = api_post("/api/sync/sessoes", {"sessoes": sessoes})
    if resp and resp.get("sucesso"):
        print(f"  ✅ Sessoes sincronizadas: {resp.get('mensagem')}")
        return True
    else:
        erro = resp.get("erro") if resp else "sem resposta"
        print(f"  ⚠️ Falha ao sincronizar sessoes: {erro}")
        return False

# ── Scraping F1.com — Piloto do Dia ──────────────────────────────────────────

def get_piloto_do_dia(etapa_nome):
    print("🕷️ Coletando Piloto do Dia via F1.com...")
    url = f"https://www.formula1.com/en/results/{TEMPORADA}/awards/driver-of-the-day"
    MAPA_GP = {
        "australia": "australia", "china": "china", "japao": "japan",
        "bahrein": "bahrain", "miami": "miami", "monaco": "monaco",
        "espanha": "spain", "canada": "canada", "austria": "austria",
        "inglaterra": "great britain", "gra bretanha": "great britain",
        "hungria": "hungary", "belgica": "belgium", "holanda": "netherlands",
        "italia": "italy", "azerbaijao": "azerbaijan", "singapura": "singapore",
        "estados unidos": "united states", "mexico": "mexico",
        "brasil": "brazil", "las vegas": "las vegas",
        "catar": "qatar", "abu dhabi": "abu dhabi"
    }
    termo = MAPA_GP.get(normalizar(etapa_nome), normalizar(etapa_nome))
    try:
        r = requests.get(url, headers=HEADERS_SCRAPING, timeout=15)
        if r.status_code != 200:
            print(f"  ⚠️ F1.com retornou {r.status_code}")
            return ""
        soup = BeautifulSoup(r.text, "html.parser")
        tabela = soup.find("table")
        if not tabela:
            return ""
        ultimo = None
        for tr in tabela.find_all("tr")[1:]:
            cols = [td.get_text(separator=" ", strip=True) for td in tr.find_all("td")]
            if len(cols) < 2:
                continue
            gp_texto = normalizar(cols[0])
            piloto = limpar_piloto_scraping(cols[1])
            if not piloto and len(cols) >= 3:
                piloto = limpar_piloto_scraping(cols[2])
            if not piloto:
                continue
            ultimo = piloto
            if termo and termo in gp_texto:
                print(f"  ✅ PD encontrado: {piloto} ({etapa_nome})")
                return piloto
        if ultimo:
            print(f"  ✅ PD (ultima corrida): {ultimo}")
            return ultimo
    except Exception as e:
        print(f"  ⚠️ Erro no scraping do PD: {e}")
    return ""

# ── Sincronizacao com PythonAnywhere ─────────────────────────────────────────

def api_post(endpoint, payload):
    try:
        r = requests.post(
            f"{API_URL}{endpoint}",
            json=payload,
            headers=HEADERS_API,
            timeout=30
        )
        return r.json()
    except Exception as e:
        print(f"  ❌ Erro API {endpoint}: {e}")
        return None

def sincronizar_resultado(etapa_nome, tipo, piloto):
    resp = api_post("/api/sync/resultado", {
        "etapa":     etapa_nome,
        "tipo":      tipo,
        "piloto":    piloto,
        "fonte":     "ergast",
        "temporada": TEMPORADA
    })
    return resp and resp.get("sucesso")

def sincronizar_standings(pilotos, construtores, round_num):
    resp = api_post("/api/sync/standings", {
        "round":        round_num,
        "temporada":    TEMPORADA,
        "pilotos":      pilotos,
        "construtores": construtores
    })
    return resp and resp.get("sucesso")

def verificar_ja_atualizado(etapa_nome):
    try:
        r = requests.get(
            f"{API_URL}/api/etapa_detalhe/{requests.utils.quote(etapa_nome)}",
            headers={"X-API-Key": API_KEY},
            timeout=15
        )
        if r.ok:
            data = r.json()
            res = data.get("resultados", {})
            return bool(res.get("corrida_p1"))
    except:
        pass
    return False

# ── Main ──────────────────────────────────────────────────────────────────────

def run():
    print("\n" + "="*60)
    print("  F1 AGENT V2 — GitHub Actions")
    print(f"  Iniciado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("="*60 + "\n")

    forcar       = os.environ.get("FORCAR", "false").lower() == "true"
    etapa_manual = os.environ.get("ETAPA_MANUAL", "").strip()

    # 0. Atualiza horarios das sessoes futuras via Ergast
    print("📅 Atualizando horários das sessões futuras...")
    sessoes_futuras = get_calendario_futuro()
    sincronizar_sessoes(sessoes_futuras)
    print()

    # 1. Descobre a ultima corrida
    print("🔍 Buscando ultima corrida no Ergast...")
    race_info = get_ultima_corrida()
    if not race_info:
        print("❌ Nenhuma corrida encontrada no Ergast.")
        sys.exit(1)

    round_num  = race_info["round"]
    race_name  = race_info["raceName"]
    etapa_nome = etapa_manual if etapa_manual else normalizar_etapa(race_name)
    print(f"  ✅ Ultima corrida: {race_name} → {etapa_nome} (Round {round_num})")

    # 2. Verifica se ja foi atualizado
    if not forcar and verificar_ja_atualizado(etapa_nome):
        print(f"\n  ℹ️ {etapa_nome} ja tem resultado no banco.")
        print("  Use 'Forçar atualização = true' para sobrescrever.")
        print("\n✅ Nada a fazer.")
        return True

    # 3. Coleta dados
    print("\n📡 Coletando dados via Ergast/Jolpi.ca...")
    corrida, vr = get_race_results(round_num)
    grid        = get_starting_grid(round_num)
    zebra       = get_zebra(round_num)
    pd          = get_piloto_do_dia(etapa_nome)

    print(f"  Corrida Top 10: {list(corrida.values())}")
    print(f"  Grid Top 3:     {list(grid.values())}")
    print(f"  VR:             {vr}")
    print(f"  PD:             {pd}")
    print(f"  Zebra:          {zebra}")

    # 4. Sincroniza resultados
    print("\n🌐 Sincronizando resultados com PythonAnywhere...")
    todos_resultados = {}
    todos_resultados.update(corrida)
    todos_resultados.update(grid)
    if vr:    todos_resultados["vr"]    = vr
    if pd:    todos_resultados["pd"]    = pd
    if zebra: todos_resultados["zebra"] = zebra

    enviados = 0
    erros    = 0
    for tipo, piloto in todos_resultados.items():
        ok = sincronizar_resultado(etapa_nome, tipo, piloto)
        if ok:
            enviados += 1
        else:
            print(f"  ⚠️ Falha ao sincronizar {tipo}: {piloto}")
            erros += 1
    print(f"  ✅ {enviados} resultados sincronizados | ❌ {erros} erros")

    # 5. Sincroniza standings
    print("\n📊 Sincronizando standings...")
    pilotos_st, construtores_st = get_standings()
    if pilotos_st:
        ok = sincronizar_standings(pilotos_st, construtores_st, round_num)
        if ok:
            print(f"  ✅ Standings sincronizados ({len(pilotos_st)} pilotos, {len(construtores_st)} equipes)")
        else:
            print("  ⚠️ Falha ao sincronizar standings")
    else:
        print("  ⚠️ Standings não disponíveis no Ergast ainda")

    print("\n" + "="*60)
    print("  ✅ F1 Agent V2 concluído!")
    print("="*60 + "\n")
    return True

if __name__ == "__main__":
    run()
