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

1. **Capacidade perdida na agenda original (minutos).** Mantém o cálculo anterior: atraso no mesmo
   dia conta como minutos perdidos; cancelar ou transferir a cirurgia para outro dia conta a duração
   completa da cirurgia. Mede a vaga que deixou de ser usada na data originalmente programada, não o
   tempo de espera do paciente.
2. **Cirurgias com agenda alterada.** Conta cada cirurgia cujo horário, sala ou situação mudou.
   Uma mudança apenas na equipe não aumenta essa métrica.
3. **Cancelamentos.** Conta movimentos que mudam uma cirurgia não cancelada para cancelada.
4. **Tempo de espera total até a nova data (minutos).** Soma o tempo entre o início originalmente
   marcado e o novo início de cada cirurgia que continua agendada. Um cancelamento não tem nova data
   e, portanto, não soma tempo de espera. Antecipações não geram espera.
5. **Restrições no limite.** Mantém as mensagens de limites operacionais e usa a quantidade de
   mensagens distintas como último desempate.

Por exemplo, para uma cirurgia de 60 minutos marcada terça às 9h:

| Resultado | Capacidade perdida na agenda original | Cirurgias com agenda alterada | Cancelamentos | Espera total |
|---|---:|---:|---:|---:|
| Mudança de sala, mesmo horário | 0 min | 1 | 0 | 0 min |
| Atraso de 20 minutos, no mesmo dia | 20 min | 1 | 0 | 20 min |
| Remarcada para quarta às 9h | 60 min | 1 | 0 | 1 dia |
| Remarcada para sexta às 9h | 60 min | 1 | 0 | 3 dias |
| Cancelada | 60 min | 1 | 1 | 0 min |

As restrições no limite são sinais operacionais, não violações. Como a capacidade da agenda original
é o primeiro critério, uma opção que perde menos capacidade pode vir antes de outra que evita
cancelamentos ou espera.

Novas decisões de auditoria registram estas métricas. Decisões anteriores são imutáveis e mantêm os
valores gravados no formato anterior.
