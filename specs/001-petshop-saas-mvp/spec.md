# Feature Specification: petshopSaas MVP

**Feature Branch**: `001-petshop-saas-mvp`

**Created**: 2026-12-25

**Status**: Draft

**Input**: User description: "Sistema SaaS multi-tenant para gestão de petshops de pequeno e médio porte, com tutores, pets, catálogo de serviços, agenda de banho e tosa, produtos/estoque, PDV simples, financeiro básico e isolamento estrito de dados entre estabelecimentos."

## Clarifications

### Session 2026-12-25

- Q: O e-mail de login de um usuário interno deve ser único em todo o SaaS ou pode se repetir em petshops diferentes? → A: E-mail único globalmente; cada usuário pertence a exatamente um petshop e o login identifica o tenant automaticamente.
- Q: Como deve funcionar a recuperação ou redefinição de senha dos usuários internos no MVP? → A: Apenas o Admin redefine a senha de usuários do seu tenant, gerando senha temporária com troca obrigatória no próximo login; sem envio de e-mail.
- Q: Quando tutores, pets, serviços, produtos ou usuários deixam de ser usados, o registro deve ser apenas inativado ou pode ser excluído definitivamente? → A: Inativação lógica (soft delete) para todos esses registros, preservando o histórico, removendo-os das novas seleções e permitindo reativação.
- Q: Uma venda já finalizada no PDV pode ser cancelada ou estornada, com devolução automática ao estoque e estorno no financeiro? → A: Cancelamento integral permitido apenas pelo Admin, com devolução automática ao estoque dos produtos, estorno integral da receita, status `cancelada` e preservação da venda original; sem estorno parcial.
- Q: O preço de um serviço deve ficar congelado no momento do agendamento ou ser calculado novamente pelo catálogo vigente no momento da venda? → A: Sem preço no agendamento; o PDV usa o preço vigente no catálogo para o porte do pet no momento da finalização da venda, podendo variar até o atendimento.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cadastro do petshop, acesso e isolamento entre tenants (Priority: P1)

Um responsável cadastra um novo petshop, cria o usuário administrador e faz login. A partir daí,
usuários internos são gerenciados por perfil (Admin, Atendente, Profissional) e cada pessoa
acessa apenas os dados e funcionalidades permitidos para o seu petshop.

**Why this priority**: Sem identidade de tenant, autenticação e autorização não é possível operar
com segurança nenhuma outra funcionalidade do SaaS.

**Independent Test**: Pode ser testado cadastrando dois petshops distintos, criando usuários de
perfis diferentes em cada um e verificando login, permissões e tentativas de acesso cruzado.

**Acceptance Scenarios**:

1. **Dado** um novo visitante, **Quando** ele cadastra um petshop com dados válidos e dados do
   administrador, **Então** o petshop e o usuário Admin são criados juntos e o Admin consegue
   fazer login.
2. **Dado** um usuário cadastrado, **Quando** ele informa credenciais válidas, **Então** o
   sistema o autentica e identifica automaticamente o petshop (tenant) ao qual pertence.
3. **Dado** um usuário com perfil Atendente, **Quando** ele tenta acessar configurações de
   usuários, **Então** o acesso é negado.
4. **Dado** um usuário autenticado no petshop A, **Quando** ele tenta consultar, editar ou
   excluir qualquer registro do petshop B, **Então** a operação é negada sem revelar os dados do
   petshop B.
5. **Dado** um profissional com atendimentos atribuídos a si, **Quando** consulta sua agenda do
   dia, **Então** vê somente os próprios atendimentos e consegue atualizar o status deles.

---

### User Story 2 - Tutores, pets e histórico de relacionamento (Priority: P2)

Uma recepcionista ou administrador cadastra tutores, vincula um ou mais pets a cada tutor,
edita e busca esses cadastros. Depois consulta o histórico simples de atendimentos e compras
relacionado ao tutor ou ao pet.

**Why this priority**: O cadastro de tutores e pets é a base operacional para agenda, PDV e
histórico de atendimentos.

**Independent Test**: Pode ser testado cadastrando tutores e pets, buscando por diferentes
critérios e consultando o histórico vazio ou preenchido de um tutor/pet.

**Acceptance Scenarios**:

1. **Dado** um usuário Admin ou Atendente autenticado, **Quando** ele cadastra um tutor com nome
   e dados de contato, **Então** o tutor fica disponível para consulta e busca no seu petshop.
2. **Dado** um tutor cadastrado, **Quando** o usuário adiciona um ou mais pets vinculados a ele,
   **Então** todos os pets ficam associados ao mesmo tutor e aos dados de saúde informados.
3. **Dado** tutores cadastrados no petshop, **Quando** o usuário busca por nome, telefone ou
   e-mail, **Então** os resultados mostram apenas correspondências do seu petshop.
4. **Dado** um pet com atendimentos ou compras registradas, **Quando** o usuário consulta o
   histórico do pet ou do tutor, **Então** vê os atendimentos e compras em ordem cronológica com
   data, descrição e valor quando aplicável.

---

### User Story 3 - Catálogo de serviços e agenda de banho e tosa (Priority: P3)

O administrador mantém o catálogo de serviços com duração estimada e preço por porte. Admin e
Atendente agendam serviços vinculando tutor, pet, serviço, profissional e horário, com bloqueio
de conflitos de agenda. Profissionais visualizam a própria agenda do dia e atualizam o status
dos atendimentos.

**Why this priority**: A agenda é o núcleo operacional do petshop e habilita a prestação e o
acompanhamento dos serviços.

**Independent Test**: Pode ser testado cadastrando serviços, criando agendamentos para um
profissional em horários distintos e sobrepostos, filtrando a agenda e realizando transições de
status com perfis diferentes.

**Acceptance Scenarios**:

1. **Dado** um Admin autenticado, **Quando** cadastra um serviço com duração estimada e preços
   por porte, **Então** o serviço fica disponível para agendamento no seu petshop.
2. **Dado** um profissional, um pet e um serviço do mesmo petshop, **Quando** o usuário agenda o
   serviço em um horário livre, **Então** o agendamento é criado com status `agendado`.
3. **Dado** um profissional com agendamento ativo em um intervalo, **Quando** outro usuário tenta
   agendar o mesmo profissional em horário sobreposto, **Então** o sistema rejeita o novo
   agendamento com mensagem clara em pt-BR.
4. **Dado** um agendamento `agendado`, **Quando** o atendimento é iniciado e depois finalizado,
   **Então** o status evolui para `em_atendimento` e depois `concluido`.
5. **Dado** um agendamento ativo e um usuário autorizado, **Quando** o agendamento é cancelado,
   **Então** o status passa a `cancelado` e o horário deixa de bloquear o profissional.
6. **Dado** um profissional autenticado, **Quando** ele filtra a agenda do dia, **Então** vê
   apenas os próprios atendimentos e pode atualizar o status deles.

---

### User Story 4 - Produtos, estoque e PDV simples (Priority: P4)

O administrador mantém produtos e seus estoques. Admin e Atendente registram entradas e ajustes
de estoque e finalizam vendas no balcão combinando produtos e serviços concluídos da agenda, com
baixa automática de estoque e escolha da forma de pagamento.

**Why this priority**: Estoque e PDV geram receita e movimentam o petshop no dia a dia; o PDV
alimenta o financeiro básico.

**Independent Test**: Pode ser testado cadastrando produtos, registrando entrada/ajuste de
estoque, finalizando vendas com produtos e serviços concluídos e conferindo estoque, itens e
pagamento.

**Acceptance Scenarios**:

1. **Dado** um Admin autenticado, **Quando** cadastra um produto com preço, estoque atual e
   estoque mínimo, **Então** o produto fica disponível para o PDV e o estoque baixo é sinalizado
   quando aplicável.
2. **Dado** um produto cadastrado, **Quando** o usuário registra uma entrada ou ajuste manual,
   **Então** o estoque atual é atualizado e a movimentação fica no histórico com data,
   quantidade e motivo.
3. **Dado** um produto com estoque suficiente e um serviço concluído, **Quando** o usuário
   finaliza uma venda no PDV com ambos, **Então** o total é calculado, o estoque do produto é
   reduzido, a forma de pagamento é registrada e uma receita é gerada automaticamente.
4. **Dado** um produto com estoque insuficiente, **Quando** o usuário tenta vender quantidade
   maior que o disponível, **Então** a venda é rejeitada com mensagem clara em pt-BR e nenhum
   estoque ou receita é alterado.
5. **Dado** um serviço cujo agendamento não está concluído (agendado, em atendimento ou
   cancelado), **Quando** o usuário tenta incluí-lo no PDV, **Então** o sistema não permite a
   inclusão.
6. **Dado** uma venda com total calculado, **Quando** o usuário escolhe dinheiro, pix, cartão de
   débito ou cartão de crédito, **Então** a venda é finalizada com a forma escolhida.
7. **Dado** uma venda finalizada e um Admin autenticado, **Quando** o Admin cancela a venda,
   **Então** o status passa a `cancelada`, o estoque dos produtos é devolvido, a receita é
   estornada integralmente e a venda original permanece no histórico.
8. **Dado** um serviço concluído cujo preço no catálogo foi alterado após o agendamento,
   **Quando** a venda é finalizada no PDV, **Então** é cobrado o preço vigente no catálogo para
   o porte do pet no momento da venda.

---

### User Story 5 - Financeiro básico do petshop (Priority: P5)

O administrador consulta receitas geradas pelas vendas, cadastra despesas manuais e obtém um
resumo por período com total de receitas, total de despesas e saldo.

**Why this priority**: Fecha o ciclo de gestão financeira básica, permitindo ao proprietário
entender o resultado do período.

**Independent Test**: Pode ser testado finalizando vendas, cadastrando despesas e conferindo o
resumo de um período vazio e de um período com movimentações.

**Acceptance Scenarios**:

1. **Dado** uma venda finalizada no PDV, **Quando** o Admin consulta as receitas do período,
   **Então** a receita correspondente aparece automaticamente com valor igual ao total da venda.
2. **Dado** um Admin autenticado, **Quando** ele cadastra uma despesa com descrição, categoria,
   valor e data, **Então** a despesa é registrada no seu petshop.
3. **Dado** um período informado, **Quando** o Admin solicita o resumo financeiro, **Então** o
   sistema exibe total de receitas, total de despesas e saldo (receitas menos despesas).
4. **Dado** um período sem receitas ou despesas, **Quando** o Admin solicita o resumo,
   **Então** os totais e o saldo são exibidos como zero.
5. **Dado** usuários de perfis Atendente ou Profissional, **Quando** tentam acessar o resumo
   financeiro ou cadastrar despesas, **Então** o acesso é negado.

---

### Edge Cases

- Tentativa de acesso cruzado entre tenants por identificador direto de tutor, pet, serviço,
  agendamento, produto, venda, despesa ou usuário: a operação é negada sem revelar a existência
  do registro de outro petshop.
- Duas pessoas tentam agendar o mesmo profissional no mesmo intervalo simultaneamente: apenas
  um agendamento é aceito e o outro recebe conflito de horário.
- Agendamento com fim exatamente igual ao início de outro: não é conflito; qualquer sobreposição
  de intervalos é conflito.
- Agendamento cancelado não bloqueia novos agendamentos no mesmo horário.
- Serviço de agendamento cancelado, agendado ou em andamento não pode ser incluído no PDV;
  somente serviço `concluido` é elegível e cada serviço concluído pode ser vendido uma única vez.
- Venda sem itens, com quantidade zero/negativa ou com produto de outro petshop é rejeitada.
- Ajuste de estoque que deixaria o saldo negativo é rejeitado sem alterar o estoque atual.
- Falha ao finalizar a venda não pode deixar estoque baixado sem receita, receita sem venda ou
  venda parcialmente registrada.
- Pet vinculado a tutor diferente do informado na venda ou no agendamento é rejeitado.
- Filtro de agenda por dia e resumo financeiro por período respeitam o fuso horário do
  estabelecimento, inclusive quando o intervalo UTC cruza a meia-noite local.
- Período financeiro com data inicial posterior à data final é rejeitado com mensagem clara.
- Tentativa de desativar o único Admin ativo do petshop é rejeitada para evitar perda de acesso
  administrativo.
- Tentativa de redefinir senha por usuário sem perfil Admin é negada; após redefinição pelo
  Admin, o usuário DEVE trocar a senha temporária no próximo login antes de acessar as demais
  funcionalidades.
- Tentativa de excluir fisicamente tutor, pet, serviço, produto ou usuário é bloqueada; a
  remoção deve ser feita por inativação, que preserva o histórico existente e impede o uso do
  registro em novos agendamentos ou vendas.
- Tentativa de cancelar uma venda já cancelada é rejeitada sem gerar nova devolução de estoque
  nem novo estorno financeiro.
- Alteração do preço de um serviço no catálogo entre o agendamento e a finalização da venda é
  refletida no valor cobrado no PDV, pois o preço é o vigente no momento da venda para o porte
  do pet.
- Campo obrigatório ausente, valor monetário inválido ou formato de data inválido é rejeitado
  com mensagem em pt-BR identificando o campo ou regra violada.
- Sessão inválida ou expirada não permite nenhuma operação autenticada.

## Requirements *(mandatory)*

### Functional Requirements

**Tenants, autenticação e autorização**

- **FR-001**: O sistema DEVE permitir o cadastro de um novo petshop com dados do estabelecimento
  e do usuário administrador, criando o tenant e o Admin em uma única operação; se qualquer dado
  for inválido, nenhum registro parcial pode ser criado.
- **FR-002**: O sistema DEVE autenticar usuários com credenciais válidas e identificar
  automaticamente o tenant ativo do usuário, sem exigir que ele informe o petshop no login.
- **FR-003**: O sistema NUNCA DEVE armazenar senhas em texto puro e NÃO DEVE revelar, em
  mensagens de erro de login, se um e-mail existe ou não. A redefinição de senha DEVE ser feita
  exclusivamente pelo Admin do tenant, gerando senha temporária com troca obrigatória no próximo
  login, sem autoatendimento por e-mail no MVP.
- **FR-004**: O sistema DEVE suportar os perfis Admin, Atendente e Profissional, com usuários
  vinculados a exatamente um tenant no MVP e com e-mail de login único em todo o SaaS.
- **FR-005**: O Admin DEVE ter acesso total às configurações do petshop, gestão de usuários,
  serviços, produtos, estoque, agenda, PDV e financeiro do seu tenant.
- **FR-006**: O Atendente DEVE poder cadastrar, editar, listar e buscar tutores e pets, gerenciar
  a agenda e registrar vendas no PDV, e NÃO DEVE acessar gestão de usuários, configurações do
  tenant nem o financeiro.
- **FR-007**: O Profissional DEVE visualizar apenas a própria agenda do dia (incluindo dados
  necessários do pet, tutor e serviço dos atendimentos atribuídos a ele) e atualizar o status dos
  próprios atendimentos, sem acesso a cadastros administrativos, PDV ou financeiro.
- **FR-008**: O Admin DEVE poder criar, editar, listar, desativar e reativar usuários internos do
  seu tenant, atribuindo um dos três perfis; o tenant DEVE manter sempre ao menos um Admin ativo.
- **FR-009**: O sistema DEVE aplicar isolamento absoluto por tenant em todas as consultas,
  alterações e exclusões de dados; nenhum usuário pode ler, editar ou excluir registros de outro
  petshop, ainda que informe identificadores diretos.

**Tutores e pets**

- **FR-010**: O sistema DEVE permitir cadastrar, editar, listar, buscar, inativar e reativar
  tutores com nome obrigatório, telefone/WhatsApp, e-mail e observações, restritos ao tenant do
  usuário.
- **FR-011**: A busca de tutores DEVE funcionar por nome, telefone/WhatsApp e e-mail, sem
  diferenciar maiúsculas/minúsculas, retornando apenas tutores do mesmo tenant.
- **FR-012**: O sistema DEVE permitir cadastrar, editar, listar, inativar e reativar pets
  vinculados a um tutor, com nome obrigatório, espécie, raça, porte, data de nascimento
  aproximada, peso e observações de saúde, alergias e comportamento; um tutor pode ter vários
  pets e cada pet pertence a um único tutor e tenant.
- **FR-013**: O sistema DEVE exibir um histórico simples, em ordem cronológica, de atendimentos
  e compras por pet e por tutor, com data, tipo, descrição, status quando aplicável e valor
  quando aplicável.

**Catálogo de serviços e agenda**

- **FR-014**: O Admin DEVE poder cadastrar, editar, listar, desativar e reativar serviços com
  nome, duração estimada e preço por porte (pequeno, médio e grande), restritos ao seu tenant.
- **FR-015**: O sistema DEVE permitir criar agendamentos vinculando tutor, pet, serviço,
  profissional, data/hora de início e observações; tutor, pet, serviço e profissional DEVEM
  pertencer ao mesmo tenant, o pet DEVE pertencer ao tutor e o profissional DEVE estar ativo no
  perfil Profissional. O agendamento NÃO DEVE congelar o preço do serviço.
- **FR-016**: O sistema DEVE impedir que o mesmo profissional tenha dois agendamentos não
  cancelados com intervalos sobrepostos, considerando a duração estimada do serviço; o conflito
  DEVE ser rejeitado com mensagem compreensível em pt-BR indicando o conflito.
- **FR-017**: Em tentativas simultâneas de agendar o mesmo profissional em horário conflitante,
  apenas um agendamento DEVE ser criado e os demais DEVEM ser rejeitados por conflito.
- **FR-018**: O sistema DEVE controlar os status do agendamento `agendado`, `em_atendimento`,
  `concluido` e `cancelado`, permitindo as transições `agendado` para `em_atendimento`,
  `em_atendimento` para `concluido`, e `agendado` ou `em_atendimento` para `cancelado`;
  `concluido` e `cancelado` são estados finais.
- **FR-019**: O sistema DEVE listar e filtrar a agenda por dia, profissional e status, usando o
  fuso horário do estabelecimento e ordenando os resultados por horário de início.
- **FR-020**: Admin e Atendente DEVEM poder visualizar e gerenciar a agenda completa do tenant e
  alterar status de qualquer agendamento; o Profissional DEVE poder alterar status apenas dos
  atendimentos atribuídos a si.

**Produtos, estoque e PDV**

- **FR-021**: O Admin DEVE poder cadastrar, editar, listar, desativar e reativar produtos com
  nome, código SKU opcional (único dentro do tenant quando informado), categoria, preço de venda,
  estoque atual e estoque mínimo; o sistema DEVE indicar estoque baixo quando o estoque atual for
  menor ou igual ao estoque mínimo.
- **FR-022**: O sistema DEVE permitir registrar entradas e ajustes manuais de estoque com
  quantidade, motivo, data/hora, usuário responsável e saldo resultante, mantendo histórico
  básico das movimentações e rejeitando ajustes que deixariam o estoque negativo.
- **FR-023**: O sistema DEVE permitir registrar vendas no PDV com um ou mais itens, combinando
  produtos e/ou serviços de agendamentos `concluido` do mesmo tenant; cada serviço concluído pode
  ser incluído em no máximo uma venda finalizada.
- **FR-024**: O sistema DEVE validar cada item da venda: quantidade inteira positiva, produto do
  mesmo tenant com estoque suficiente e serviço concluído elegível; venda sem itens DEVE ser
  rejeitada.
- **FR-025**: A venda PODE ser associada a um tutor e, opcionalmente, a um pet do tutor para fins
  de histórico; itens de serviço oriundos de agendamento DEVEM herdar automaticamente o tutor e o
  pet do agendamento.
- **FR-026**: Ao finalizar uma venda, o sistema DEVE calcular o total pela soma de quantidade vezes
  preço unitário de cada item, registrar uma forma de pagamento entre dinheiro, pix, cartão de
  débito e cartão de crédito, baixar automaticamente o estoque dos produtos vendidos e registrar
  a movimentação de saída correspondente. Para itens de serviço, o preço unitário DEVE ser o
  preço vigente no catálogo do serviço para o porte do pet no momento da finalização da venda.
- **FR-027**: A finalização da venda, a baixa de estoque e a geração da receita DEVEM ocorrer de
  forma atômica; qualquer falha DEVE cancelar toda a operação sem efeitos parciais.

**Financeiro básico**

- **FR-028**: O sistema DEVE registrar automaticamente uma receita para cada venda finalizada no
  PDV, vinculada à venda de origem, com valor igual ao total da venda e data/hora da finalização.
- **FR-029**: O Admin DEVE poder cadastrar despesas manuais com descrição, categoria, valor e
  data, restritas ao seu tenant.
- **FR-030**: O sistema DEVE fornecer um resumo financeiro por período (data inicial e final
  inclusivas, interpretadas no fuso do estabelecimento) com total de receitas, total de despesas
  e saldo igual a receitas menos despesas; período sem lançamentos DEVE retornar zeros e período
  com data inicial posterior à final DEVE ser rejeitado.

**Regras transversais**

- **FR-031**: Todos os valores monetários DEVEM ser tratados com precisão decimal exata (duas
  casas decimais), sem uso de ponto flutuante em armazenamento ou cálculos.
- **FR-032**: Datas e horários DEVEM ser armazenados em UTC e exibidos, filtrados e
  interpretados no fuso horário configurado do estabelecimento (padrão `America/Sao_Paulo`).
- **FR-033**: O sistema DEVE validar campos obrigatórios, formatos e regras de negócio em todas
  as operações, retornando mensagens de erro compreensíveis em pt-BR que identifiquem o campo ou
  regra violada, sem expor detalhes internos.
- **FR-034**: O sistema NÃO DEVE permitir que operações de leitura ou escrita retornem dados de
  outro tenant, inclusive em listagens, buscas, filtros, históricos, relatórios e mensagens de
  erro.
- **FR-035**: A remoção de tutores, pets, serviços, produtos e usuários DEVE ser lógica
  (inativação), preservando o histórico e bloqueando exclusão física; registros inativos NÃO
  DEVEM aparecer em novas seleções, agendamentos ou vendas, mas DEVEM permanecer visíveis em
  históricos e lançamentos já existentes e PODEM ser reativados.
- **FR-036**: O Admin DEVE poder cancelar integralmente uma venda já finalizada, alterando seu
  status para `cancelada`, devolvendo automaticamente ao estoque a quantidade de cada produto
  vendido com a respectiva movimentação de entrada, gerando estorno financeiro de valor igual ao
  total da venda vinculado à venda original e preservando a venda e seus itens no histórico;
  cancelamento parcial, cancelamento por outros perfis e segundo cancelamento NÃO DEVEM ser
  permitidos. O cancelamento, a devolução ao estoque e o estorno DEVEM ocorrer de forma atômica,
  e o total de receitas do período DEVE ser líquido de estornos.

### Key Entities *(include if feature involves data)*

- **Tenant (Petshop)**: Estabelecimento cliente do SaaS; contém nome, fuso horário e dados de
  configuração; todos os demais registros pertencem a exatamente um tenant.
- **User (Usuário interno)**: Pessoa que acessa o sistema; contém nome, e-mail de login, perfil
  (Admin, Atendente ou Profissional), situação ativa/inativa e vínculo com um tenant.
- **Tutor**: Cliente do petshop; contém nome, telefone/WhatsApp, e-mail, observações e vínculo
  com um tenant; pode possuir vários pets.
- **Pet**: Animal de estimação de um tutor; contém nome, espécie, raça, porte, data de nascimento
  aproximada, peso, observações de saúde/alergias/comportamento e vínculo com tutor e tenant.
- **Service (Serviço)**: Serviço oferecido pelo petshop (ex.: banho, tosa higiênica, tosa
  completa, corte de unhas); contém nome, duração estimada, preços por porte e situação.
- **Appointment (Agendamento)**: Atendimento de um serviço para um pet, tutor e profissional em
  data/hora de início; contém status, observações, vínculo com tenant e não armazena preço, que
  é obtido do catálogo no momento da venda.
- **Product (Produto)**: Item vendável no PDV; contém nome, SKU opcional, categoria, preço de
  venda, estoque atual, estoque mínimo e vínculo com tenant.
- **Stock Movement (Movimentação de estoque)**: Registro histórico de entrada, ajuste ou saída de
  produto; contém tipo, quantidade, saldo resultante, motivo, data/hora, usuário responsável e
  vínculo com produto e tenant.
- **Sale (Venda)**: Registro de venda no PDV; contém itens, total, forma de pagamento, data/hora,
  tutor/pet opcionais, usuário responsável, vínculo com tenant e status (`finalizada` ou
  `cancelada`).
- **Sale Item (Item da venda)**: Produto ou serviço incluído em uma venda; contém referência ao
  item, descrição, quantidade, preço unitário e subtotal.
- **Financial Entry (Lançamento financeiro)**: Receita, estorno de receita ou despesa do
  petshop; receitas e estornos são gerados automaticamente a partir de vendas e despesas são
  manuais; contém tipo, descrição, categoria quando aplicável, valor, data, origem e vínculo com
  tenant.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um novo petshop consegue concluir o cadastro do estabelecimento e do Admin e
  realizar o primeiro login em menos de 3 minutos.
- **SC-002**: Um Admin ou Atendente consegue cadastrar um tutor com pelo menos um pet em menos de
  2 minutos; buscas de tutores retornam resultados em menos de 2 segundos.
- **SC-003**: 100% das tentativas de agendamento com sobreposição de horário para o mesmo
  profissional são bloqueadas, inclusive em tentativas simultâneas, sem criar agendamentos
  duplicados.
- **SC-004**: Um usuário consegue finalizar uma venda no PDV com até 10 itens em menos de 2
  minutos, e 100% das vendas finalizadas refletem a baixa de estoque e a receita correspondente
  sem divergências.
- **SC-005**: 100% das tentativas de acesso cruzado entre tenants nos testes de segurança são
  bloqueadas sem exposição de dados de outro petshop.
- **SC-006**: 100% dos resumos financeiros por período conferem com a soma das receitas de vendas
  finalizadas menos as despesas cadastradas, com valores exatos em duas casas decimais.
- **SC-007**: 100% dos erros de validação e de regra de negócio testados exibem mensagem
  compreensível em pt-BR identificando o campo ou a regra violada.
- **SC-008**: 100% dos filtros de agenda por dia, profissional e status retornam os atendimentos
  corretos em menos de 2 segundos, respeitando o fuso horário do estabelecimento.
- **SC-009**: 100% das vendas canceladas pelo Admin têm o estoque dos produtos devolvido e a
  receita estornada integralmente, contribuindo com zero no total de receitas líquido do período,
  sem duplicar movimentações em tentativas repetidas de cancelamento.
- **SC-010**: 100% das vendas de serviços concluídos usam o preço vigente no catálogo para o porte
  do pet no momento da finalização, refletindo alterações de preço feitas após o agendamento.

## Assumptions

- O MVP atende petshops de pequeno e médio porte e permite cadastro self-service de novos
  petshops, sem aprovação manual.
- Cada usuário pertence a exatamente um tenant no MVP; o e-mail de login é globalmente único e é
  usado para identificar automaticamente o tenant ativo.
- Não há autoatendimento de recuperação de senha por e-mail no MVP; somente o Admin redefine
  senhas do seu tenant, com troca obrigatória no próximo login.
- Tutores, pets, serviços, produtos e usuários não são excluídos fisicamente; a remoção é feita
  por inativação lógica, com preservação do histórico e possibilidade de reativação.
- Cancelamento de venda é integral, exclusivo do Admin e sem estorno parcial no MVP.
- O preço de serviço não é congelado no agendamento; o valor cobrado é o preço vigente no catálogo
  para o porte do pet no momento da finalização da venda no PDV.
- Os três perfis e suas permissões são fixos no MVP, conforme os requisitos funcionais: Admin
  com acesso total; Atendente com tutores, pets, agenda, PDV e consulta ao catálogo; Profissional
  com apenas sua agenda e atualização de status dos próprios atendimentos.
- A moeda do MVP é o real brasileiro (BRL), com valores exibidos em duas casas decimais.
- O fuso horário do estabelecimento é configurável, com padrão `America/Sao_Paulo`.
- Os portes de pet considerados para preço de serviço são pequeno, médio e grande.
- Cada venda no PDV possui uma única forma de pagamento; pagamentos divididos entre formas não
  fazem parte do MVP.
- Observações de saúde do pet são texto livre e não constituem prontuário veterinário clínico.
- O histórico de tutor/pet é derivado de agendamentos e vendas registradas, sem necessidade de
  lançamento manual separado.
- Não há sistemas legados nem integrações obrigatórias no MVP.
- Fora do escopo do MVP (não implementar agora): emissão de nota fiscal (NF-e/NFS-e), integração
  direta com gateways de pagamento ou maquininhas, envio automático de mensagens via WhatsApp e
  prontuário veterinário clínico completo.
