# identity

## Призначення

Користувачі, вхід і ролі в проєкті. Паролі зберігаються як хеш argon2. Вхід видає access-токен (30 хв) і refresh-токен (7 днів), обидва JWT HS256. Власник проєкту керує учасниками. Останнього власника не можна прибрати чи понизити. Пароль нового учасника і новий пароль мають від 10 символів.

## Сутності

- `users` (`UserRow`): `id`, `email` (унікальний), `name`, `password_hash`, `created_at`.
- `memberships` (`MembershipRow`): `id`, `user_id`, `project_id`, `role` (`owner`, `analyst`, `viewer`). Пара користувач і проєкт унікальна.

## Публічний API (`api.py`)

- `current_user()`: залежність FastAPI, повертає `CurrentUser` або 401.
- `project_access(minimum=Role.VIEWER)`: залежність, що перевіряє роль у проєкті з шляху, інакше 403.
- `create_user(s, email, name, password)`, `grant(s, user_id, project_id, role)`, `project_ids_of(s, user_id)`, `role_in(s, user_id, project_id)`
- `Role`, `CurrentUser`

Вхід, зміну пароля і керування учасниками реалізує власний роутер модуля (`/api/auth`, `/api/projects/{project_id}/members`).

## Події

Не публікує і не слухає.

## Залежності

Тільки `shared`.

## Приклад

```python
@router.get("/{project_id}/x")
def x(project_id: int, user=Depends(project_access(Role.ANALYST))): ...
```
