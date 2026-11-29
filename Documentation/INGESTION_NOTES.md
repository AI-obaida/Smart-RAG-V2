# Ingestion Notes

1. Read `knowledge_base/metadata.csv` as the document catalog; use `doc_id` as the stable identifier.
2. Ingest only the text body for retrieval, or strip the title/source footer into metadata fields if the pipeline supports structured metadata. Avoid embedding source URLs as ordinary semantic text unless that is intentional.
3. Preserve the original `Doc_XX` IDs in the inverted index and evaluation output so retrieval results can be traced back to source files.
4. Do not split a document into multiple records unless the implementation explicitly supports chunk IDs and parent-document IDs.
5. The CSV uses UTF-8 with BOM for broad spreadsheet compatibility. TXT files are UTF-8.
6. This package does not include a generated inverted index, TF-IDF matrix, embeddings, or database records.
