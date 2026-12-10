import unittest
from datetime import date, datetime

from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Caja, Venta
from app.services import reportes


class ReportesTest(unittest.TestCase):
    def test_clasificacion_por_acceso_y_turno(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            bano_1 = Caja(operador="Ana", servicio="Baño 1")
            bano_2 = Caja(operador="Ana", servicio="Baño 2")
            casos = [
                (bano_1, "bano", "Uso de Baño", False, 10),
                (bano_2, None, "Uso de Baño", False, 10),
                (bano_1, None, "Ducha", False, 10),
                (bano_1, None, "Pase libre", True, 10),
                (None, "bano", "Uso de Baño", False, 10),
                (bano_1, "bano", "Uso de Baño", False, 11),
            ]
            for i, (caja, tipo, nombre, pase, dia) in enumerate(casos, 1):
                db.add(Venta(ticket=f"T{i}", caja=caja, tipo_acceso=tipo,
                             servicio_nombre=nombre, es_pase_libre=pase,
                             creado_en=datetime(2026, 12, dia, 12, i),
                             monto=0 if pase else 500, forma_pago="efectivo"))
            db.commit()

            dia = date(2026, 12, 10)
            for categoria, tickets in {"bano_1": ["T1", "T4"], "bano_2": ["T2"],
                                       "duchas": ["T3"]}.items():
                with self.subTest(categoria=categoria):
                    ventas = reportes.get_ventas(db, dia, dia, categoria=categoria)
                    self.assertEqual([v.ticket for v in ventas], tickets)
                    excel = load_workbook(reportes.reporte_ventas_excel(ventas, "Ventas", "Prueba"))
                    self.assertEqual(excel.active["D5"].value, reportes.CATEGORIAS[categoria])
                    self.assertEqual(reportes.reporte_ventas_pdf(ventas, "Ventas", "Prueba").read(4), b"%PDF")

            resumen = reportes.resumen_anual(db, 2026)
            excel = load_workbook(reportes.reporte_anual_excel(resumen))
            self.assertEqual(list(excel.active.values)[-4:], [
                ("Baño 1", 3, 1000), ("Baño 2", 1, 500), ("Duchas", 1, 500),
                ("Sin clasificar", 1, 500),
            ])
            self.assertEqual(reportes.reporte_anual_pdf(resumen).read(4), b"%PDF")
