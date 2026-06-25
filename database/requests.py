from sqlalchemy import select, text
from database.db import async_session_maker
from database.models import User, Transaction, TransactionType, UserRole, Reward

async def get_user(tg_id: int) -> User | None:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        return result.scalar_one_or_none()

async def register_user(tg_id: int, username: str | None, full_name: str) -> User:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = result.scalar_one_or_none()
        
        if not user:
            user = User(
                telegram_id=tg_id,
                username=username,
                full_name=full_name,
                role=UserRole.USER
            )
            session.add(user)
            await session.commit()
            result = await session.execute(select(User).where(User.telegram_id == tg_id))
            return result.scalar_one()
        return user

async def update_phone(tg_id: int, phone: str):
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = result.scalar_one_or_none()
        if user:
            user.phone_number = phone
            await session.commit()

async def add_points(tg_id: int, cash_amount: int, cashback_percent: int, staff_id: int) -> tuple[int, int]:
    points_to_add = int(cash_amount * (cashback_percent / 100))
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = result.scalar_one_or_none()
        if user:
            user.balance += points_to_add
            user.exp += points_to_add
            user.level = (user.exp // 100) + 1
            
            tx = Transaction(
                user_id=tg_id,
                staff_id=staff_id,
                amount=points_to_add,
                tx_type=TransactionType.EARN,
                description=f"Кешбек за чек на суму {cash_amount} грн"
            )
            session.add(tx)
            await session.commit()
            return points_to_add, user.balance
        return 0, 0

async def seed_rewards_if_empty():
    async with async_session_maker() as session:
        await session.execute(text("DELETE FROM rewards"))
        await session.commit()
        
        default_rewards = [
            Reward(title="Класика маленька", description="Еспресо, фільтр-кава, допіо або капучино S", price=70),
            Reward(title="Класика велика", description="Великий капучино XL, лате або флет вайт", price=100),
            Reward(title="Холодні напої (малі)", description="Айс-лате або стандартний еспресо-тонік", price=90),
            Reward(title="Холодні напої (великі)", description="Великий еспресо-тонік або бамбл кава", price=120),
            Reward(title="Авторські напої", description="Фірмовий раф, матча-лате або сезонні рецепти", price=150),
        ]
        session.add_all(default_rewards)
        await session.commit()

async def get_available_rewards() -> list[Reward]:
    await seed_rewards_if_empty()
    async with async_session_maker() as session:
        result = await session.execute(select(Reward).where(Reward.is_available == True))
        return list(result.scalars().all())

async def get_reward_by_id(reward_id: int) -> Reward | None:
    async with async_session_maker() as session:
        result = await session.execute(select(Reward).where(Reward.id == reward_id))
        return result.scalar_one_or_none()

async def create_spending_coupon(tg_id: int, reward_id: int) -> Transaction | None:
    async with async_session_maker() as session:
        user_res = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = user_res.scalar_one_or_none()
        reward_res = await session.execute(select(Reward).where(Reward.id == reward_id))
        reward = reward_res.scalar_one_or_none()
        
        if user and reward and user.balance >= reward.price:
            user.balance -= reward.price
            
            tx = Transaction(
                user_id=tg_id,
                staff_id=None,
                amount=reward.price,
                tx_type=TransactionType.SPEND,
                description=f"Купон: {reward.title}"
            )
            session.add(tx)
            await session.commit()
            await session.refresh(tx)
            return tx
        return None

async def get_transactions_history(tg_id: int, limit: int = 5) -> list[Transaction]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Transaction)
            .where(Transaction.user_id == tg_id)
            .order_by(Transaction.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

async def get_transaction_by_id(tx_id: int) -> Transaction | None:
    async with async_session_maker() as session:
        result = await session.execute(select(Transaction).where(Transaction.id == tx_id))
        return result.scalar_one_or_none()

async def mark_coupon_as_used(tx_id: int, staff_id: int):
    async with async_session_maker() as session:
        result = await session.execute(select(Transaction).where(Transaction.id == tx_id))
        tx = result.scalar_one_or_none()
        if tx:
            tx.staff_id = staff_id
            await session.commit()