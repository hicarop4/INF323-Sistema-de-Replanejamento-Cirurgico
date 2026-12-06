# Métricas de impacto do replanejamento

Métricas usadas antes e depois da atualização. A ordem abaixo define
como o sistema ordena as opções; valores menores vêm primeiro.

## Antes

1. **Tempo de sala perdido:** atraso em minutos quando a cirurgia era movida no mesmo dia; duração
   completa se fosse cancelada ou transferida para outro dia.
2. **Pacientes afetados:** contava cirurgias cujo horário, sala ou situação mudava. Uma troca apenas
   na equipe não era contada.
3. **Restrições no limite:** lista de condições operacionais exatamente no limite; a quantidade de
   itens era usada como desempate.

A comparação era lexicográfica: tempo de sala, pacientes afetados e quantidade de restrições.

## Agora

As opções são ordenadas lexicograficamente nesta ordem:

1. **Tempo de sala afetado (minutos).** Mantém o cálculo anterior: atraso no mesmo dia conta como
   minutos afetados; cancelar ou transferir a cirurgia para outro dia conta a duração completa da
   cirurgia. Mede o impacto na agenda original, não o tempo em que a clínica fica sem funcionar.
2. **Cirurgias com agenda alterada.** Conta cada cirurgia cujo horário, sala ou situação mudou.
   Uma mudança apenas na equipe não aumenta essa métrica.
3. **Restrições no limite.** Mantém as mensagens de limites operacionais e usa a quantidade de
   mensagens distintas como último desempate. Esse critério é interno e não aparece nos cartões de
   opções apresentados ao usuário.

Por exemplo, para uma cirurgia de 60 minutos marcada terça às 9h:

| Resultado | Tempo de sala afetado | Cirurgias com agenda alterada |
|---|---:|---:|
| Mudança de sala, mesmo horário | 0 min | 1 |
| Atraso de 20 minutos, no mesmo dia | 20 min | 1 |
| Remarcada para outro dia | 60 min | 1 |
| Cancelada | 60 min | 1 |

As restrições no limite são sinais operacionais, não violações. O tempo de sala afetado é o primeiro
critério; portanto, uma opção com menor impacto na agenda original pode vir antes de outra com mais
restrições no limite.

Novas decisões de auditoria registram as métricas ativas e as restrições usadas no desempate.
Decisões anteriores são imutáveis e mantêm os valores gravados no formato anterior.
