import csv, subprocess, sys, time, pathlib
import argparse, os, datetime
parser=argparse.ArgumentParser(description='Teste local de recuperação SimMAP (issue #12)')
parser.add_argument('--rede',default='guimabus');parser.add_argument('--ciclo',default=15,type=int);parser.add_argument('--espera',default=2,type=float);parser.add_argument('--confirmar-teste-local',action='store_true')
a=parser.parse_args()
if not a.confirmar_teste_local: parser.error('Usar --confirmar-teste-local para interromper o pipeline local')
os.chdir(pathlib.Path(__file__).resolve().parents[3])
rede,ciclo,espera=a.rede,a.ciclo,a.espera
pasta=pathlib.Path('docs/evidencias')/('12-recuperacao-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
pasta.mkdir(parents=True,exist_ok=False)
ciclo, espera = int(ciclo), float(espera)
if ciclo <= 0 or espera < 0: raise SystemExit('Configuração inválida')
pasta = pathlib.Path(pasta)
def compose(*args, check=True, timeout=15):
    p = subprocess.run(['docker','compose',*args], capture_output=True,text=True,encoding="utf-8",errors="replace",check=check,timeout=timeout)
    return p.stdout.strip()
def estado():
    try:
        return int(compose('exec','-T','redis','redis-cli','GET',f'ciclo:{rede}',timeout=5))
    except (ValueError, subprocess.SubprocessError): return None
def offsets(nome):
    try:
        s=compose('exec','-T','kafka','/opt/kafka/bin/kafka-consumer-groups.sh','--bootstrap-server','kafka:9092','--all-groups','--describe',check=False,timeout=30)
        (pasta/nome).write_text(s,encoding='utf-8')
    except subprocess.SubprocessError as e:
        (pasta/nome).write_text(str(e),encoding='utf-8')
def proximo(anterior, limite=75, minimo=None):
    inicio=time.monotonic()
    while time.monotonic()-inicio<limite:
        atual=estado()
        if atual is not None and atual>anterior and (minimo is None or atual>=minimo): return atual
        time.sleep(.25)
    return None
def primeira_publicacao_desde(inicio_utc):
    logs = compose(
        'logs', '--no-color', '--timestamps',
        '--since', inicio_utc.isoformat(), 'pipeline', timeout=30
    )
    for linha in logs.splitlines():
        if 'publicado em posicoes.brutas' not in linha:
            continue
        _, separador, mensagem = linha.partition('|')
        if not separador or not mensagem.strip():
            continue
        timestamp = mensagem.strip().split()[0]
        hora = datetime.datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        if hora >= inicio_utc:
            return hora, logs
    return None, logs

inicial=estado()
if inicial is None: raise SystemExit('Redis sem ciclo publicado; iniciar o protótipo primeiro.')
print('A verificar um novo ciclo antes de provocar falhas...',flush=True)
if proximo(inicial, 45) is None: raise SystemExit('Pipeline sem novos ciclos; teste abortado.')
with (pasta/'resultados.csv').open('w',newline='',encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow([
        'repeticao', 'ultimo_ciclo_antes', 'primeiro_ciclo_novo_redis',
        'redis_desde_kill_s', 'redis_desde_start_s', 'intervalo_entre_ciclos_s',
        'criterio_30s_redis_desde_kill', 'primeira_publicacao_kafka_utc',
        'kafka_desde_start_s', 'criterio_30s_kafka_desde_start', 'nota',
    ])
    for i in range(1,6):
        offsets(f'{i}-offsets-antes.txt')
        anterior=estado()
        if anterior is None: raise SystemExit('Sem ciclo antes da falha')
        print(f'Repetição {i}/5: a interromper pipeline local',flush=True)
        t0=time.monotonic()
        try:
            compose('kill','pipeline')
            time.sleep(espera)
        finally:
            t1 = time.monotonic()
            inicio_arranque_utc = datetime.datetime.now(datetime.timezone.utc)
            minimo = int(inicio_arranque_utc.timestamp())
            compose('start', 'pipeline', timeout=60)
        # Ignora backlog anterior à ordem de arranque.
        novo=proximo(anterior,75,minimo)
        agora=time.monotonic()
        total=round(agora-t0,3) if novo is not None else ''
        arranque=round(agora-t1,3) if novo is not None else ''
        intervalo=novo-anterior if novo is not None else ''
        resultado=('PASS' if total<30 else 'FAIL') if novo is not None else 'TIMEOUT'
        hora_publicacao, logs = primeira_publicacao_desde(inicio_arranque_utc)
        tempo_kafka = (
            round((hora_publicacao - inicio_arranque_utc).total_seconds(), 3)
            if hora_publicacao is not None else ''
        )
        resultado_kafka = (
            'SEM_REGISTO' if hora_publicacao is None
            else 'PASS' if tempo_kafka < 30 else 'FAIL'
        )

        w.writerow([
            i, anterior, novo if novo is not None else '', total, arranque,
            intervalo, resultado,
            hora_publicacao.isoformat() if hora_publicacao is not None else '',
            tempo_kafka, resultado_kafka,
            'Kafka: log de publicação do motor. Redis: primeiro estado observado. '
            'Perda de ciclos por confirmar.',
        ])
        f.flush()
        print(f'Kafka desde arranque: {tempo_kafka} s ({resultado_kafka})', flush=True)
        print(f'Redis desde interrupção: {total} s ({resultado})', flush=True)
        (pasta / f'{i}-pipeline.log').write_text(logs, encoding='utf-8')
        offsets(f'{i}-offsets-depois.txt')
        if novo is None: raise SystemExit('Sem recuperação observada; restantes repetições não executadas.')
        if i<5 and proximo(novo,45) is None: raise SystemExit('Pipeline não estabilizou.')
print(f'Evidências: {pasta}')
