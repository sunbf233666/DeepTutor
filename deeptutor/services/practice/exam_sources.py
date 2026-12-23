"""Known local exam editions shared by the student library and rehearsals.

A known original PDF is sufficient for a source label. It never supplies an
answer or grants access. The rehearsal exporter additionally verifies the
complete field fingerprint before copying any record. Curated solutions use
their own question-image fingerprints.
"""

# Original PDF digest -> fingerprint of the exported fields. Three approved
# papers share the upload directory with private imports, so paths, names and
# years alone cannot identify safe records. Never export an unreviewed edit.
EXAM_SNAPSHOTS = {
    # 2020 浙江卷 (22)
    "a7f6a199abda893b556d769f4d27f9db6104c99d49ecdcb5c62140edb130a8c7": "2fe859e332736fd8b50be17d03591bda4f8e96dad111107a4346beb7d6e6d26f",
    # 2021 浙江卷 (22)
    "0fe0cb5edd91dc862b8453ba7ec705ea7d0029a28847c993c381cc0be6241e25": "58e1a45560d51df9f9b24b81983d680ef42b8bdc7b6cb1c5d002000c40fce20b",
    # 2022 浙江卷 (22)
    "9f30d4382c8bc67e6b4051ef76526de22a8838211d0a9b353582dc73205d481f": "6d1385ff16b2bb07a51f2e33a6af75bab63f28204c01ced10a86855f0fb96fb2",
    # 2023 新课标Ⅰ卷 (22)
    "009f7fc761e05596dafc29c8714481725deec40e37e09ef90b5cbef85157e848": "14fe15319c8f33ea6ce0d29e7d90496eab20eda69a53882f069750dc2941892e",
    # 2024 新课标Ⅰ卷 (19)
    "76b353a6cc76e01840a3f2092a57bcdccd8c26ecdb598562d3d670729c13720b": "f14499067fe44dd4af5aed33cfaa30020eb7f903822c2d4b72e4c4df8427d58c",
    # 2025 全国一卷 (19)
    "221aeea90ccb7fb26c181693d06618170931038a73732c1018b02aa7feb4379a": "158141bf692de2e2b7219dda908367932fb0bef23382aa5174f8bd0cf4a2f4e8",
    # 2026 全国一卷 (19)
    "6a6cef2b2392f212a563ed4594a1e44c965bfcb585ec5ae35895afcd86991ac5": "775d54c2ecbb1537ddf6d93efd6e2ec92fa7541bbb6b64ee1bff697e7834bc01",
    # 2024 新课标Ⅱ卷 (19)
    "0c36577fb1b30822ae1108ae56fa6ff37edc368d62441bf36d857e458b9a9e1c": "bb0c375ee225bfec2ed6b73a9300953ed9d5ad935f96960d12e1c8d8984223af",
    # 2026 全国二卷 (19)
    "9dd89bf36ada151e3afba9fababb9bea363f8a05d7afd82034b22db9f089a1ee": "86d90b2962486eb21a6bc00a5ab3ffecfc1c24cec83db690a15804d105098fbb",
    # 2026 北京卷 (21)
    "48b32fe2eb1fb0256925d64ee8cd7a47e0ad12619764e1418218ee1732e3fbb3": "6ce9e9ef11f29a95b04703229e1e4c490afac145c70b242ed20a6f5c41415426",
}
