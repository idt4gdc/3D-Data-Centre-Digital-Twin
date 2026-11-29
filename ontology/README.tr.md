# IDT ontolojisi — Turtle / OWL dosyaları (v0.2, taslak)

Kaynak: [`../docs/tr/ontoloji-sema-taslagi.md`](../docs/tr/ontoloji-sema-taslagi.md) (v0.2). Bu dosyalar o taslağın makinece okunur karşılığıdır.

| Dosya | İçerik |
|---|---|
| `idt-ontology.ttl` | OWL 2 şeması: sınıflar, nesne ve veri özellikleri, nicelik özellikleri, açıklama özellikleri |
| `idt-vocab.ttl` | SKOS kavram şemaları (kanıt türü dahil), gözlenebilir özellik kataloğu (`op:`), algoritma, görev, ölçü, hiperparametre ve yordam örnekleri, köken belgeleri (`doc:`), yerel birimler |
| `idt-shapes.ttl` | SHACL kuralları (şema taslağı §12, kural 1–17) |
| `idt-examples.ttl` | Kalıpları gösteren örnek veri (Bitnet K1/K4, K4-U25, emisyon faktörleri, FPGA modeli, GPU havuzu) |

## Tasarım kararları

- **Hizalama:** SOSA, PROV-O, ML-Schema, QUDT ve OWL-Time çekirdek sınıfları için `rdfs:subClassOf` yazıldı. Brick ve
  OPC UA DI eşleşmeleri **aday** olduğundan mantıksal aksiyom değil, `idt:alignmentCandidate` açıklamasıdır.
- **Dış ontolojiler `owl:imports` edilmedi.** Kullanılan dış terimler yalnızca bildirildi. Bir akıl yürütücüyle
  çalışırken SOSA, PROV-O ve ML-Schema ayrıca yüklenmelidir.
- **Birimli değerler** `qudt:QuantityValue` düğümleridir; `idt:hasQuantity` alt özellikleriyle bağlanır. Kanıt türü ve
  köken bu düğümdedir. SHACL'ın görebilmesi için düğümler açıkça `a qudt:QuantityValue` ile tiplenmelidir.
- **`idt:locatedIn` fonksiyonel değildir:** Özellik zinciri (`mountedIn ∘ locatedIn`) nedeniyle OWL 2 DL'de
  fonksiyonel yapılamaz. Tekliği SHACL ile denetlenir. `idt:mountedIn` de `hasMounting ∘ inRack` zinciriyle tanımlıdır.
- **SKOS niteleyicileri** (`idt:evidenceKind`, `idt:phase` …) `idt:conceptQualifier` altında toplanır; değer aralıkları
  `skos:Concept`'tir.

## Doğrulama durumu

- **Ayrıştırma:** Dört dosya N3.js 1.17.2 ve Oxigraph 0.4.11 ile hatasız ayrıştı (113 sınıf, 247 nesne özelliği,
  88 veri özelliği). Bütün etiket, tanım ve açıklamalar Türkçe (`@tr`) ve İngilizce (`@en`) olarak verilir; İngilizce
  sürüm: [`README.md`](README.md).
- **Son ekler:** `idt:mountedIn` (Device → Rack, `hasMounting ∘ inRack` zincirinin kısayolu) ve `idt:EvidenceKind` sınıfı
  (kanıt kavramları; `idt:evidenceKind` ilişkisinin değer aralığı). Sözlükteki kanıt kavramları bu sınıfla açıkça tiplendi.
- **Tutarlılık:**
  - Sözlükte ve örneklerde kullanılan 189 `idt:` teriminin hepsi şemada tanımlı.
  - Şemadaki her terimin `@tr` ve `@en` etiketi var.
  - Kullanılan bütün kavram, `op:`, `doc:`, `ref:` ve `proc:` terimleri sözlükte tanımlı.
  - Örneklerde alan (domain) ve değer aralığı (range) ihlali yok.
- **Yapılmayanlar:**
  - **SHACL kuralları çalıştırılmadı.** Bir SHACL motoruyla (ör. pySHACL ya da Apache Jena SHACL) denenmeli; kurallar
    örnek veriye karşı elle gözden geçirildi.
  - **OWL akıl yürütücüyle tutarlılık denetimi yapılmadı** (ör. HermiT ya da Protégé).
  - **QUDT birim IRI'leri** kullanılacak QUDT sürümüne göre doğrulanmalı.

Doğrulama komut örnekleri (pySHACL kuruluysa):

```powershell
pyshacl -s idt-shapes.ttl -e idt-ontology.ttl -i rdfs -a idt-examples.ttl
```

Not: `-a`, SHACL-AF kurallarını (kural 10, PSU yedekliliği) etkinleştirir. Kavram şemaları için `idt-vocab.ttl`
dosyası veri grafına eklenmelidir (pySHACL'da örnek dosyayla birleştirilerek).
