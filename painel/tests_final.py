"""F6.3 - Testes automatizados do projeto final (validação, autorização, auditoria e adaptadores com mocks).

Destino: /opt/console/app/painel/tests_final.py
Rodar (no Debian, banco temporário, sem tocar nos serviços reais):
  cd /opt/console/app
  CONSOLE_SECRET_KEY=teste CONSOLE_DB=/tmp/teste-console.sqlite3 /opt/console/venv/bin/python manage.py test painel.tests_final -v 2
Mocks isolam o SSH, o agente e o RabbitMQ; eles NÃO substituem a demonstração real (seção 11).
"""
from unittest import mock

from cryptography.fernet import Fernet

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings

from . import tarefas
from .integracao import dhcp, dns
from .integracao.erros import ErroConsole
from .models import EventoAuditoria, ImagemLab, InstanciaLab, PerfilLab, RegistroDNS, ReservaDHCP, Tarefa

# Chave descartável gerada a cada execução (nenhuma chave fica versionada).
CHAVE_FERNET = Fernet.generate_key().decode()


def remoto_ok(saida):
    return {"saida": saida, "erro": "", "status": 0}


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("criar_perfis", verbosity=0)
        call_command("importar_dns", verbosity=0)
        call_command("criar_catalogo_lab", verbosity=0)
        for nome in ("administrador", "operador", "leitor"):
            u = User.objects.create_user(nome + "1", password="SenhaForte!2026")
            u.groups.add(Group.objects.get(name=nome))

    def entrar(self, nome):
        self.assertTrue(self.client.login(username=nome + "1", password="SenhaForte!2026"))

    def rodar_fila(self):
        while (t := tarefas.pegar_proxima()) is not None:
            tarefas.executar(t)


class AutorizacaoEAuditoria(Base):
    def test_leitor_nao_escreve_e_recusa_e_auditada(self):
        self.entrar("leitor")
        r = self.client.post("/api/operar/acao/", {"servico": "apache2", "acao": "restart"})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(EventoAuditoria.objects.filter(acao="acesso.recusado", resultado="recusado").exists())
        self.assertEqual(self.client.get("/api/auditoria/").status_code, 403)

    def test_operador_nao_altera_configuracao(self):
        self.entrar("operador")
        self.assertEqual(self.client.post("/api/config/vsftpd/definir/", {"valor": "10"}).status_code, 403)
        self.assertEqual(self.client.post("/api/dns/salvar/", {"nome": "x", "tipo": "A", "valor": "192.168.100.9"}).status_code, 403)

    def test_operador_ve_so_a_propria_auditoria(self):
        self.entrar("administrador")
        self.client.get("/api/logs/?servico=ssh")
        self.client.logout()
        self.entrar("operador")
        d = self.client.get("/api/auditoria/").json()
        self.assertEqual(d["escopo"], "proprias")
        self.assertTrue(all(e["usuario"] == "operador1" for e in d["eventos"]))

    def test_auditoria_imutavel(self):
        e = EventoAuditoria.objects.create(recurso="x", acao="teste", resultado="sucesso")
        with self.assertRaises(PermissionError):
            e.save()
        with self.assertRaises(PermissionError):
            e.delete()
        if connection.vendor == "sqlite":
            from .auditoria import TRIGGERS

            with connection.cursor() as c:
                for sql in TRIGGERS:
                    c.execute(sql)
            with self.assertRaises(Exception):
                EventoAuditoria.objects.filter(pk=e.pk).update(resultado="falha")

    @override_settings(LOGIN_MAX_FALHAS=2)
    def test_bloqueio_de_login(self):
        for _ in range(2):
            self.client.post("/login/", {"username": "leitor1", "password": "errada"})
        r = self.client.post("/login/", {"username": "leitor1", "password": "SenhaForte!2026"})
        self.assertContains(r, "Muitas tentativas")


class CicloDeVida(Base):
    def test_reiniciar_cria_tarefa_idempotente_e_conclui(self):
        self.entrar("operador")
        r1 = self.client.post("/api/operar/acao/", {"servico": "apache2", "acao": "restart", "chave_idempotencia": "k1"})
        r2 = self.client.post("/api/operar/acao/", {"servico": "apache2", "acao": "restart", "chave_idempotencia": "k1"})
        self.assertEqual(r1.status_code, 202)
        self.assertEqual(r1.json()["id"], r2.json()["id"])
        r3 = self.client.post("/api/operar/acao/", {"servico": "apache2", "acao": "stop", "chave_idempotencia": "k2"})
        self.assertEqual(r3.status_code, 409)  # operação concorrente no mesmo serviço
        with mock.patch("painel.integracao.remoto.executar", return_value=remoto_ok("estado=active\n")):
            self.rodar_fila()
        t = Tarefa.objects.get(pk=r1.json()["id"])
        self.assertEqual(t.estado, "concluida")

    def test_timeout_vira_resultado_desconhecido(self):
        self.entrar("operador")
        self.client.post("/api/operar/acao/", {"servico": "vsftpd", "acao": "restart"})
        with mock.patch("painel.integracao.remoto.executar", side_effect=tarefas.TimeoutRemoto()):
            self.rodar_fila()
        self.assertEqual(Tarefa.objects.get(recurso="vsftpd").estado, "desconhecido")

    def test_config_fora_da_faixa(self):
        self.entrar("administrador")
        r = self.client.post("/api/config/ssh/definir/", {"valor": "99"})
        self.assertEqual(r.status_code, 400)


class DNS(Base):
    def test_validacoes(self):
        with self.assertRaises(ErroConsole):
            dns.validar({"nome": "site", "tipo": "A", "valor": "10.0.0.1"})  # fora da rede
        with self.assertRaises(ErroConsole):
            dns.validar({"nome": "site", "tipo": "CNAME", "valor": "mail"})  # CNAME com A existente
        with self.assertRaises(ErroConsole):
            dns.validar({"nome": "Inválido!", "tipo": "A", "valor": "192.168.100.30"})
        ok = dns.validar({"nome": "intranet", "tipo": "CNAME", "valor": "site"})
        self.assertEqual(ok["valor"], "site")

    def test_criar_registro_gera_zona_e_confere_serial(self):
        self.entrar("administrador")
        r = self.client.post("/api/dns/salvar/", {"zona": "empresa.test", "nome": "intranet", "tipo": "A",
                                                 "valor": "192.168.100.30", "ttl": "300"})
        self.assertEqual(r.status_code, 202, r.content)
        t = Tarefa.objects.get(pk=r.json()["id"])
        serial = t.parametros["serial"]
        enviado = {}

        def falso(op, *args, entrada=None, timeout=30):
            enviado["texto"] = entrada
            return remoto_ok(f"validacao=OK\nserial={serial}\n")

        with mock.patch("painel.integracao.remoto.executar", side_effect=falso):
            self.rodar_fila()
        t.refresh_from_db()
        self.assertEqual(t.estado, "concluida", t.erro)
        self.assertIn("intranet", enviado["texto"])
        self.assertIn(str(serial), enviado["texto"])

    def test_zona_recusada_ressincroniza_banco(self):
        self.entrar("administrador")
        # primeira versão aplicada
        r = self.client.post("/api/dns/salvar/", {"nome": "a1", "tipo": "A", "valor": "192.168.100.31"})
        s = Tarefa.objects.get(pk=r.json()["id"]).parametros["serial"]
        with mock.patch("painel.integracao.remoto.executar", return_value=remoto_ok(f"serial={s}\n")):
            self.rodar_fila()
        # segunda: o servidor recusa (named-checkzone)
        self.client.post("/api/dns/salvar/", {"nome": "a2", "tipo": "A", "valor": "192.168.100.32"})
        with mock.patch("painel.integracao.remoto.executar", return_value={"saida": "", "erro": "erro", "status": 4}):
            self.rodar_fila()
        self.assertTrue(RegistroDNS.objects.filter(nome="a1").exists())
        self.assertFalse(RegistroDNS.objects.filter(nome="a2").exists())


class DHCP(Base):
    def test_validacoes(self):
        with self.assertRaises(ErroConsole):
            dhcp.validar_reserva({"mac": "08:00:27:aa:bb:cc", "ip": "192.168.100.120", "hostname": "x"})  # na faixa
        with self.assertRaises(ErroConsole):
            dhcp.validar_reserva({"mac": "08:00:27:aa:bb:cc", "ip": "192.168.100.10", "hostname": "x"})  # servidor
        with self.assertRaises(ErroConsole):
            dhcp.validar_reserva({"mac": "08:00:27:aa:bb:cc", "ip": "192.168.100.21", "hostname": "x"},
                                 concessoes=[{"ip": "192.168.100.21", "mac": "08:00:27:00:00:01", "estado": "ativa"}])
        ok = dhcp.validar_reserva({"mac": "08-00-27-AA-BB-CC", "ip": "192.168.100.20", "hostname": "ubuntu"})
        self.assertEqual(ok["mac"], "08:00:27:aa:bb:cc")

    def test_reserva_gera_config_kea(self):
        ReservaDHCP.objects.create(mac="08:00:27:aa:bb:cc", ip="192.168.100.20", hostname="ubuntu")
        import json

        cfg = json.loads(dhcp.gerar_config())
        sub = cfg["Dhcp4"]["subnet4"][0]
        self.assertEqual(sub["reservations"][0]["ip-address"], "192.168.100.20")
        self.assertNotIn("routers", json.dumps(cfg))


@override_settings(LAB={"agente_url": "http://192.168.56.1:8765", "agente_token": "t" * 40, "cap_vcpu": 2,
                        "cap_ram_mb": 3000, "cota_por_usuario": 1, "prontidao_max_s": 600, "porta_rdp": 3389,
                        "chave_fernet": CHAVE_FERNET})
class Laboratorio(Base):
    def _solicitar(self, perfil="pequeno", chave=""):
        return self.client.post("/api/lab/solicitar/", {"imagem": ImagemLab.objects.first().pk,
                                                        "perfil": PerfilLab.objects.get(nome=perfil).pk,
                                                        "chave_idempotencia": chave})

    def test_cota_e_idempotencia(self):
        self.entrar("operador")
        r1 = self._solicitar(chave="abc")
        r2 = self._solicitar(chave="abc")
        self.assertEqual(r1.json()["id"], r2.json()["id"])
        self.assertEqual(self._solicitar(chave="def").status_code, 409)  # cota de 1
        self.assertEqual(InstanciaLab.objects.count(), 1)

    def test_capacidade(self):
        self.entrar("administrador")
        self.assertEqual(self._solicitar("medio").status_code, 202)  # 2 vCPU
        self.client.logout()
        self.entrar("operador")
        r = self._solicitar("pequeno")
        self.assertEqual(r.status_code, 409)
        self.assertIn("Capacidade", r.json()["mensagem"])

    def test_provisionar_ate_disponivel_e_outro_usuario_nao_ve(self):
        from .integracao import laboratorio

        self.entrar("operador")
        self._solicitar()
        respostas = {"POST": {"uuid": "u-1"},
                     "GET": {"estado": "running", "pronto": True, "ip": "192.168.100.101", "uuid": "u-1"}}
        with mock.patch.object(laboratorio, "agente", side_effect=lambda m, *a, **k: respostas[m]), \
             mock.patch.object(laboratorio, "_rdp_aberto", return_value=True):
            self.rodar_fila()
            laboratorio.verificar_prontidao()
        inst = InstanciaLab.objects.get()
        self.assertEqual(inst.estado, "disponivel")
        self.assertEqual(inst.tarefa.estado, "concluida")
        acesso = self.client.get("/api/lab/instancias/").json()["instancias"][0]["acesso"]
        self.assertEqual(acesso["endereco"], "192.168.100.101:3389")
        self.client.logout()
        self.entrar("leitor")
        self.assertEqual(self.client.get("/api/lab/instancias/").json()["instancias"], [])
        self.assertEqual(self.client.post("/api/lab/excluir/", {"id": inst.pk}).status_code, 403)


class Paginas(Base):
    def test_paginas_renderizam(self):
        self.entrar("administrador")
        for url in ("/tarefas/", "/auditoria/", "/servicos/operar/", "/dns/", "/dhcp/", "/laboratorio/", "/mensageria/"):
            with mock.patch("painel.integracao.remoto.executar", return_value=remoto_ok("valor=10\n")):
                self.assertEqual(self.client.get(url).status_code, 200, url)
