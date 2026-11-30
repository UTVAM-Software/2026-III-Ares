"""[NUEVO] Pruebas del Control WiFi continuo (mantener presionado = moverse)."""
import json
from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User, Group
from usuarios.models import Usuario, Rol
from core.models import Robot, Mision, Asignacion, Orden
from core.views import WIFI_DURACION_MS, WIFI_VIGENCIA_S
from telemetria.models import Evento

TOKEN = 'token-de-prueba-control-continuo-32c'


class ControlContinuoTests(TestCase):
    def setUp(self):
        admin = User.objects.create_superuser('admin_cc', 'admin_cc@example.test', 'StrongPassword1!')
        self.pa = Usuario.objects.create(user=admin, email=admin.email, nombre='Admin', rol=Rol.objects.get(nombre='Administrador'))
        self.op = User.objects.create_user('oper_cc', 'oper_cc@example.test', 'StrongPassword1!')
        self.op.groups.add(Group.objects.get(name='Operador'))
        self.pop = Usuario.objects.create(user=self.op, email=self.op.email, nombre='Operador', rol=Rol.objects.get(nombre='Operador'))
        self.robot = Robot.objects.create(codigo='CC-01', nombre='Robot', creador=self.pa, credencial='', ultima_conexion=timezone.now())
        self.robot.set_credential(TOKEN); self.robot.save()
        self.mission = Mision.objects.create(nombre='Mision CC', zona='Zona', robot=self.robot, creador=self.pa,
                                             operador_responsable=self.pop, estado='en_curso')
        self.assignment = Asignacion.objects.create(mision=self.mission, usuario=self.pop)
        self.client.force_login(self.op)

    def enviar(self, accion):
        return self.client.post(reverse('core:control_wifi_orden', kwargs={'pk': self.mission.pk}), {'accion': accion})

    def consultar(self):
        return self.client.post(reverse('telemetria:device_poll', kwargs={'code': self.robot.codigo}), data=json.dumps({}),
                                content_type='application/json', HTTP_AUTHORIZATION='Bearer ' + TOKEN)

    def test_orden_corta_y_sin_esperar_confirmacion(self):
        antes = timezone.now()
        respuesta = self.enviar('avanzar')
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()['ok'])
        self.assertNotIn('Esperando', respuesta.json()['mensaje'])
        orden = Orden.objects.get(asignacion=self.assignment)
        self.assertEqual(orden.duracion_ms, WIFI_DURACION_MS)
        self.assertLessEqual(orden.vencimiento, antes + timedelta(seconds=WIFI_VIGENCIA_S + 1))

    def test_repeticiones_no_llenan_la_bitacora(self):
        for _ in range(5): self.assertEqual(self.enviar('avanzar').status_code, 200)
        self.assertEqual(Orden.objects.filter(asignacion=self.assignment).count(), 5)
        self.assertEqual(Evento.objects.filter(accion='Orden WiFi: avanzar').count(), 1)
        self.enviar('parar')
        self.assertEqual(Evento.objects.filter(accion='Orden WiFi: parar').count(), 1)

    def test_robot_recibe_la_mas_reciente_y_las_viejas_vencen(self):
        self.enviar('avanzar'); self.enviar('avanzar'); self.enviar('girar_izquierda')
        datos = self.consultar().json()
        self.assertEqual(len(datos['ordenes']), 1)
        self.assertEqual(datos['ordenes'][0]['accion'], 'girar_izquierda')
        viejas = Orden.objects.filter(asignacion=self.assignment, accion='avanzar')
        self.assertEqual(set(viejas.values_list('resultado', flat=True)), {'vencida'})
        self.assertEqual(self.consultar().json()['ordenes'], [])

    def test_confirmacion_lenta_dentro_de_la_vigencia(self):
        # [NUEVO] En el punto de acceso de un telefono la confirmacion puede tardar ~1.5 s
        from unittest import mock
        self.enviar('avanzar')
        orden_id = self.consultar().json()['ordenes'][0]['id']
        despues = timezone.now() + timedelta(seconds=1.5)
        with mock.patch('django.utils.timezone.now', return_value=despues):
            respuesta = self.client.post(reverse('telemetria:device_ack', kwargs={'code': self.robot.codigo}),
                                         data=json.dumps({'id': orden_id, 'resultado': 'aceptada'}),
                                         content_type='application/json', HTTP_AUTHORIZATION='Bearer ' + TOKEN)
        self.assertEqual(respuesta.status_code, 200)

    def test_parar_se_permite_sin_enlace_y_movimiento_no(self):
        self.robot.ultima_conexion = timezone.now() - timedelta(minutes=1); self.robot.save()
        self.assertEqual(self.enviar('avanzar').status_code, 400)
        self.assertEqual(self.enviar('parar').status_code, 200)

    def test_pagina_usa_control_continuo(self):
        pagina = self.client.get(reverse('core:control_wifi'))
        self.assertContains(pagina, 'Mantén presionado para moverte; suelta para parar.')
        self.assertContains(pagina, 'pointerdown')
        self.assertContains(pagina, 'keyup')


class CredencialRapidaTests(TestCase):
    """[NUEVO] El robot consulta varias veces por segundo sin repetir el hash lento."""
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        admin = User.objects.create_superuser('admin_cr', 'admin_cr@example.test', 'StrongPassword1!')
        pa = Usuario.objects.create(user=admin, email=admin.email, nombre='Admin', rol=Rol.objects.get(nombre='Administrador'))
        self.robot = Robot.objects.create(codigo='CR-01', nombre='Robot', creador=pa, credencial='')
        self.robot.set_credential(TOKEN); self.robot.save()

    def test_acierto_se_recuerda_y_no_repite_el_hash(self):
        from unittest import mock
        self.assertTrue(self.robot.check_credential(TOKEN))
        with mock.patch('core.models.check_password') as lento:
            self.assertTrue(self.robot.check_credential(TOKEN))
            lento.assert_not_called()

    def test_fallo_no_se_recuerda(self):
        self.assertFalse(self.robot.check_credential('otra-credencial-equivocada-de-32-c'))
        self.assertFalse(self.robot.check_credential('otra-credencial-equivocada-de-32-c'))

    def test_cambiar_credencial_invalida_la_anterior(self):
        self.assertTrue(self.robot.check_credential(TOKEN))
        self.robot.set_credential('credencial-nueva-para-el-robot-0001'); self.robot.save()
        self.assertFalse(self.robot.check_credential(TOKEN))

    def test_desactivar_robot_revoca_aunque_este_recordada(self):
        self.assertTrue(self.robot.check_credential(TOKEN))
        self.robot.activo = False; self.robot.save()
        self.assertFalse(self.robot.check_credential(TOKEN))
