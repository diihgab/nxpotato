<p align="center"><img src="assets/banner.svg" alt="NXPotato — Maximum performance. Minimum graphics." width="100%"></p>

<p align="center"><a href="README.md">English</a> · <strong>Português (Brasil)</strong></p>

# NXPotato

Toolkit de otimização de desempenho para [NXNative](https://github.com/seedds/nxnative) em dispositivos Apple Silicon com memória limitada.

> [!WARNING]
> **Alpha comunitário experimental.** Esta versão oferece infraestrutura de testes e colaboração; ainda não inclui um patch de desempenho comprovado para Zelda. Espere recursos incompletos, incompatibilidades específicas por jogo e mudanças que quebrem configurações anteriores. Nunca utilize sua única cópia de um save.

Testes da comunidade são bem-vindos: envie resultados controlados em [Relatórios de desempenho](https://github.com/diihgab/nxpotato/issues/new?template=performance.yml), problemas reproduzíveis em [Issues](https://github.com/diihgab/nxpotato/issues) e coordene experimentos em [Discussions](https://github.com/diihgab/nxpotato/discussions).

O NXPotato mantém os arquivos dos jogos fora do repositório e adiciona perfis portáteis, saves isolados, benchmarks reproduzíveis, ferramentas BYML conservadoras e um launcher macOS mínimo a uma instalação funcional do NXNative. É um projeto comunitário independente, sem afiliação ou endosso da Nintendo, Apple, Discord, NXNative ou qualquer publicadora.

> Cada usuário deve fornecer dados de jogos obtidos legalmente e respeitar as leis e licenças aplicáveis. O NXPotato não distribui jogos, firmware, chaves, shaders ou recursos extraídos.

## Estado atual

A versão é **v0.1.0-alpha**. A fundação está implementada; resultados de otimização ainda não são anunciados. Os testes públicos servirão para produzir as evidências e a matriz de compatibilidade necessárias aos futuros perfis de desempenho.

| Recurso | Estado |
|---|---|
| Configuração portátil | Implementado |
| Perfis experimentais de 30/40/60 FPS | Implementado |
| Saves isolados para jogo e benchmark | Implementado |
| Métricas de memória, frames e residency | Implementado |
| Launcher nativo macOS | Implementado, experimental |
| Detecção automática pelo Discord | Implementada pela identidade do processo |
| Adapter de Discord Rich Presence | Experimental; requer SDK oficial |
| Leitor BYML v7 e patch pontual de bool | Experimental |
| Otimizações de texturas, mipmaps, LOD e residency | Planejadas |

Esta versão não promete 60 FPS estáveis nem redução comprovada de RAM.

## Máquina de referência

MacBook Pro com Apple M2, GPU integrada de 10 núcleos, 8 GB de memória unificada e macOS.

## Instalação

```sh
git clone https://github.com/diihgab/nxpotato.git
cd nxpotato
./scripts/setup-config
```

Edite `config/paths.env` e valide sem iniciar o jogo:

```sh
./scripts/check-setup
```

Depois crie um snapshot isolado do save configurado:

```sh
./scripts/refresh-test-save
```

## Execução e benchmarks

```sh
./scripts/play-profile fps-30
./scripts/play-profile fps-40
./scripts/play-profile fps-60

./scripts/run-profile fps-30 --label rota-fixa
./scripts/compare-runs
```

O NXPotato se recusa a iniciar uma segunda instância do `dmhost` e nunca encerra uma instância já aberta.

## Perfis

- `base`: defaults conservadores.
- `fps-30`, `fps-40`, `fps-60`: metas de FPS.
- `metal4-off`: altera apenas `DM_PSO_MTL4`.
- `prefetch-on`: altera apenas `DM_NVN_PREFETCH`.
- `upscaler-game`: altera apenas `DM_UPSCALER`.

São experimentos, não recomendações universais. Compare apenas uma variável por vez.

## BYML

As ferramentas recebem arquivos soltos fornecidos pelo usuário; nenhum arquivo extraído é publicado.

```sh
./scripts/inspect-byml caminho/arquivo.bgyml
./scripts/patch-byml-bool entrada.bgyml saida.bgyml --set Exemplo=false
```

O patcher modifica somente booleans inline no dicionário raiz de BYML v7 little-endian. Consulte [docs/byml.md](docs/byml.md).

## Launcher

```sh
./launcher/build-app.sh
```

O bundle genérico é instalado em `~/Applications/NXPotato.app` e apenas referencia este checkout. O Rich Presence é opcional e depende do Social SDK oficial do Discord, que não é redistribuído.

## Solução de problemas

- Execute `./scripts/check-setup` para localizar caminhos inválidos.
- Preserve o diretório de uma execução com falha, especialmente `log.txt` e `exit.json`.
- Remova overlays ao investigar crashes e confirme primeiro o baseline.
- Coletores usam `LC_ALL=C` e também aceitam vírgula decimal defensivamente.

Arquitetura, benchmarks e configuração detalhada estão em [docs/](docs/). Consulte também [ROADMAP.md](ROADMAP.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [LICENSE](LICENSE) e [NOTICE](NOTICE).
