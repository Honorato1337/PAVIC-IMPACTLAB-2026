# Atividade 02 — Processamento de Imagens JPG com Biblioteca STB (Sequencial e Multithread)

**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  
**Professor:** Antonio Souto Rodriguez  

Aplicação em C++17 usando `stb_image.h` e `stb_image_write.h` para carregar imagens `.jpg`, aplicar filtros de **Tons de Verde** e **Inversão de Cores** em modo **Sequencial** e **Multithread (`std::thread`)**, comparar o desempenho com `std::chrono::high_resolution_clock` e salvar os resultados em `.jpg` e `.png`.

## Como compilar e executar

```bash
g++ -O2 -std=c++17 -Wall -Wextra -pthread -Iinclude main.cpp -o stb_multithread
./stb_multithread imagem.jpg
```

## Saídas geradas (`1920×1080`)
- `saida_verde_seq.jpg` / `saida_verde_mt.png`
- `saida_invertida_seq.jpg` / `saida_invertida_mt.png`
