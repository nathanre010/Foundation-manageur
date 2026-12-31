"""Précharge les départements Foundation Roleplay.

Révision : 0008
Révision précédente : 0007
"""
from alembic import op
from sqlalchemy import text

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        text(
            """
            INSERT INTO departments (code, name, description, active)
            VALUES
                ('SEC', 'Sécurité', 'Protection du site en univers RP.', TRUE),
                ('RCH', 'Recherche', 'Expériences et études RP.', TRUE),
                ('MED', 'Médical', 'Soins et suivi médical RP.', TRUE),
                ('ADM', 'Administration', 'Administration générale.', TRUE),
                ('RNS', 'Renseignement', 'Informations et enquêtes RP.', TRUE),
                ('MNT', 'Maintenance', 'Entretien des installations RP.', TRUE),
                ('INT', 'Intervention', 'Opérations spécialisées RP.', TRUE),
                ('DET', 'Détention', 'Gestion des détenus RP.', TRUE),
                ('ETH', 'Éthique', 'Contrôle des activités RP.', TRUE),
                ('DIR', 'Direction', 'Gestion supérieure RP.', TRUE)
            ON CONFLICT (code) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    raise RuntimeError(
        "Les départements préchargés sont des données partagées et ne sont pas supprimés automatiquement."
    )
