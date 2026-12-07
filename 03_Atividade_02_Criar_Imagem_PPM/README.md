# Atividade 02 — Criar Imagem PPM (C++)

**Grupo:** Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco  
**Professor:** Antonio Souto Rodriguez  

Programa em C++17 padrão (`criar_imagem_ppm.cpp`) que gera uma imagem **PPM P3 (ASCII RGB)** de resolução `640×360` (`230.400` pixels com canais no intervalo `[0, 255]`), contendo céu em degradê crepuscular, sol com halo radial, montanhas, lago com reflexo ondulado e barra de calibração RGB.

## Como compilar e executar

```bash
g++ -O2 -std=c++17 -Wall -Wextra criar_imagem_ppm.cpp -o criar_imagem_ppm
./criar_imagem_ppm
```

Arquivo gerado: `imagem_criada.ppm`.
