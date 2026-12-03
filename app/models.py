from datetime import datetime

from .extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum("admin", "user", name="user_role"),
        nullable=False,
        default="user",
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    mahasiswa = db.relationship(
        "Mahasiswa", back_populates="user", uselist=False
    )


class Periode(db.Model):
    __tablename__ = "periodes"

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(150), nullable=False)
    tahun_akademik = db.Column(db.String(20), nullable=False)
    kuota = db.Column(db.Integer, nullable=False, default=0)
    buffer_cadangan = db.Column(db.Integer, nullable=False, default=0)
    ambang_min = db.Column(db.Numeric(5, 2), nullable=False, default=55)
    gate_sktm = db.Column(db.Boolean, nullable=False, default=True)
    gate_dtks = db.Column(db.Boolean, nullable=False, default=True)
    gate_eksklusif = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(
        db.Enum("draft", "aktif", "selesai", name="periode_status"),
        nullable=False,
        default="draft",
    )
    tanggal_mulai = db.Column(db.Date)
    tanggal_selesai = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    pendaftarans = db.relationship(
        "Pendaftaran", back_populates="periode", cascade="all, delete-orphan"
    )
    hasils = db.relationship(
        "Hasil", back_populates="periode", cascade="all, delete-orphan"
    )

    __table_args__ = (db.UniqueConstraint("nama", "tahun_akademik", name="uq_periode"),)


class Mahasiswa(db.Model):
    __tablename__ = "mahasiswas"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        unique=True,
    )
    nim = db.Column(db.String(30), unique=True, nullable=False)
    nama = db.Column(db.String(150), nullable=False)
    prodi = db.Column(db.String(100), nullable=False)
    fakultas = db.Column(db.String(100))
    angkatan = db.Column(db.Integer, nullable=False)
    status_aktif = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship("User", back_populates="mahasiswa")
    pendaftarans = db.relationship(
        "Pendaftaran", back_populates="mahasiswa", cascade="all, delete-orphan"
    )


class Pendaftaran(db.Model):
    __tablename__ = "pendaftarans"

    id = db.Column(db.Integer, primary_key=True)
    periode_id = db.Column(
        db.Integer, db.ForeignKey("periodes.id", ondelete="CASCADE"), nullable=False
    )
    mahasiswa_id = db.Column(
        db.Integer, db.ForeignKey("mahasiswas.id", ondelete="CASCADE"), nullable=False
    )
    penghasilan = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    jumlah_tanggungan = db.Column(db.SmallInteger, nullable=False, default=1)
    status_yatim = db.Column(
        db.Enum("tidak", "yatim", "piatu", "yatim_piatu", name="status_yatim"),
        nullable=False,
        default="tidak",
    )
    prestasi = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    punya_sktm = db.Column(db.Boolean, nullable=False, default=False)
    terdaftar_dtks = db.Column(db.Boolean, nullable=False, default=False)
    beasiswa_lain = db.Column(db.Boolean, nullable=False, default=False)
    catatan = db.Column(db.Text)
    status_verifikasi = db.Column(
        db.Enum("baru", "terverifikasi", "ditolak", name="status_verifikasi"),
        nullable=False,
        default="baru",
    )
    diverifikasi_oleh = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    diverifikasi_pada = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    periode = db.relationship("Periode", back_populates="pendaftarans")
    mahasiswa = db.relationship("Mahasiswa", back_populates="pendaftarans")
    verifikator = db.relationship("User", foreign_keys=[diverifikasi_oleh])
    hasil = db.relationship(
        "Hasil",
        back_populates="pendaftaran",
        uselist=False,
        cascade="all, delete-orphan",
    )
    dokumens = db.relationship(
        "Dokumen",
        back_populates="pendaftaran",
        cascade="all, delete-orphan",
        order_by="Dokumen.id",
    )

    __table_args__ = (
        db.UniqueConstraint("periode_id", "mahasiswa_id", name="uq_pendaftaran"),
    )


class FuzzyVariabel(db.Model):
    __tablename__ = "fuzzy_variabels"

    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(50), unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)
    tipe = db.Column(db.Enum("input", "output", name="fuzzy_tipe"), nullable=False)
    tipe_data = db.Column(
        db.Enum("numerik", "kategorik", name="fuzzy_tipe_data"),
        nullable=False,
        default="numerik",
    )
    domain_min = db.Column(db.Numeric(12, 2))
    domain_max = db.Column(db.Numeric(12, 2))
    satuan = db.Column(db.String(30))
    keterangan = db.Column(db.Text)

    himpunans = db.relationship(
        "FuzzyHimpunan",
        back_populates="variabel",
        cascade="all, delete-orphan",
        order_by="FuzzyHimpunan.urutan",
    )


class FuzzyHimpunan(db.Model):
    __tablename__ = "fuzzy_himpunans"

    id = db.Column(db.Integer, primary_key=True)
    variabel_id = db.Column(
        db.Integer,
        db.ForeignKey("fuzzy_variabels.id", ondelete="CASCADE"),
        nullable=False,
    )
    nama = db.Column(db.String(50), nullable=False)
    bentuk = db.Column(
        db.Enum("segitiga", "trapesium", "kategorik", name="fuzzy_bentuk"),
        nullable=False,
    )
    params = db.Column(db.JSON)
    nilai_tegas = db.Column(db.Numeric(6, 4))
    urutan = db.Column(db.SmallInteger, nullable=False, default=1)

    variabel = db.relationship("FuzzyVariabel", back_populates="himpunans")

    __table_args__ = (
        db.UniqueConstraint("variabel_id", "nama", name="uq_himpunan"),
    )


class FuzzyRule(db.Model):
    __tablename__ = "fuzzy_rules"

    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    antecedent = db.Column(db.JSON, nullable=False)
    consequent = db.Column(db.String(50), nullable=False)
    aktif = db.Column(db.Boolean, nullable=False, default=True)
    keterangan = db.Column(db.String(255))


class Hasil(db.Model):
    __tablename__ = "hasils"

    id = db.Column(db.Integer, primary_key=True)
    periode_id = db.Column(
        db.Integer, db.ForeignKey("periodes.id", ondelete="CASCADE"), nullable=False
    )
    pendaftaran_id = db.Column(
        db.Integer,
        db.ForeignKey("pendaftarans.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    skor = db.Column(db.Numeric(8, 6), nullable=False)
    peringkat = db.Column(db.Integer, nullable=False)
    rekomendasi = db.Column(
        db.Enum("lolos", "cadangan", "tidak_lolos", "gugur", name="rekomendasi"),
        nullable=False,
    )
    detail_json = db.Column(db.JSON)
    keputusan_final = db.Column(
        db.Enum("diterima", "ditolak", "cadangan", name="keputusan_final")
    )
    alasan_override = db.Column(db.Text)
    diputuskan_oleh = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    diputuskan_pada = db.Column(db.DateTime)
    dihitung_pada = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    periode = db.relationship("Periode", back_populates="hasils")
    pendaftaran = db.relationship("Pendaftaran", back_populates="hasil")
    pemutus = db.relationship("User", foreign_keys=[diputuskan_oleh])


class Dokumen(db.Model):
    __tablename__ = "dokumens"

    id = db.Column(db.Integer, primary_key=True)
    pendaftaran_id = db.Column(
        db.Integer,
        db.ForeignKey("pendaftarans.id", ondelete="CASCADE"),
        nullable=False,
    )
    jenis = db.Column(
        db.Enum("sktm", "kk", "dtks", "lainnya", name="dokumen_jenis"),
        nullable=False,
    )
    nama_asli = db.Column(db.String(255), nullable=False)
    nama_simpan = db.Column(db.String(255), unique=True, nullable=False)
    mime = db.Column(db.String(100))
    ukuran = db.Column(db.Integer)
    status = db.Column(
        db.Enum("menunggu", "valid", "tidak_valid", name="dokumen_status"),
        nullable=False,
        default="menunggu",
    )
    catatan = db.Column(db.Text)
    diunggah_oleh = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    diunggah_pada = db.Column(db.DateTime, default=datetime.utcnow)
    diverifikasi_oleh = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    diverifikasi_pada = db.Column(db.DateTime)

    pendaftaran = db.relationship("Pendaftaran", back_populates="dokumens")
    pengunggah = db.relationship("User", foreign_keys=[diunggah_oleh])
    verifikator = db.relationship("User", foreign_keys=[diverifikasi_oleh])


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    aksi = db.Column(db.String(100), nullable=False)
    entitas = db.Column(db.String(100), nullable=False)
    entitas_id = db.Column(db.Integer)
    data_sebelum = db.Column(db.JSON)
    data_sesudah = db.Column(db.JSON)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])
