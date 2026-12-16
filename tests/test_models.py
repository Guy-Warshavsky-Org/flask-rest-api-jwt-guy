from app import db
from app.models import Item, Store, Tag, User


def test_password_hashing_and_check(app):
    with app.app_context():
        user = User(username="alice")
        user.set_password("s3cret")

        db.session.add(user)
        db.session.commit()

        assert user.password_hash != "s3cret"
        assert user.check_password("s3cret")
        assert not user.check_password("wrong-password")


def test_store_cascade_deletes_items_and_tags(app):
    with app.app_context():
        user = User(username="owner")
        user.set_password("pw")
        db.session.add(user)
        db.session.commit()

        store = Store(name="Store 1", user_id=user.id)
        db.session.add(store)
        db.session.commit()

        item = Item(name="Item 1", price=10.0, store_id=store.id)
        tag = Tag(name="Tag 1", store_id=store.id)
        db.session.add_all([item, tag])
        db.session.commit()

        assert Item.query.count() == 1
        assert Tag.query.count() == 1

        db.session.delete(store)
        db.session.commit()

        assert Item.query.count() == 0
        assert Tag.query.count() == 0


def test_user_cascade_deletes_stores_items_and_tags(app):
    with app.app_context():
        user = User(username="owner2")
        user.set_password("pw")
        db.session.add(user)
        db.session.commit()

        store = Store(name="Store 2", user_id=user.id)
        db.session.add(store)
        db.session.commit()

        item = Item(name="Item 2", price=20.0, store_id=store.id)
        tag = Tag(name="Tag 2", store_id=store.id)
        db.session.add_all([item, tag])
        db.session.commit()

        assert Store.query.count() == 1
        assert Item.query.count() == 1
        assert Tag.query.count() == 1

        db.session.delete(user)
        db.session.commit()

        assert Store.query.count() == 0
        assert Item.query.count() == 0
        assert Tag.query.count() == 0

