from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from .models import Driver, Route


class DriverDetailsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user('manager.driver@example.test')
        cls.other = User.objects.create_user('other.driver@example.test')
        cls.staff = User.objects.create_user('staff.driver@example.test', sacco=cls.manager.sacco, role=User.Role.OPERATIONS)
        cls.driver = Driver.objects.create(fleet=cls.manager.sacco, name='Example Driver', phone='0700000000', licence_reference='EX1')
        cls.route = Route.objects.create(fleet=cls.manager.sacco, name='Example Route', start_point='Depot', end_point='Town')
        cls.foreign = Route.objects.create(fleet=cls.other.sacco, name='Private Route', start_point='Other', end_point='Other')

    def data(self, **changes):
        return dict({'name':'Updated Driver', 'phone':'0711111111', 'licence_reference':'EX2', 'routes':[self.route.pk]}, **changes)

    def test_driver_cells_link_to_details_and_edit_forms(self):
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse('drivers')), reverse('driver_detail', args=[self.driver.pk]))
        self.assertContains(self.client.get(reverse('drivers')), reverse('edit_drivers', args=[self.driver.pk])+'#id_phone')
        self.assertContains(self.client.get(reverse('driver_detail', args=[self.driver.pk])), 'Edit details and routes')

    def test_manager_updates_driver_details_and_multiple_routes(self):
        self.client.force_login(self.manager)
        second = Route.objects.create(fleet=self.manager.sacco, name='Second Route', start_point='Depot', end_point='Market')
        data=self.data();data['routes'].append(second.pk)
        self.assertRedirects(self.client.post(reverse('edit_drivers', args=[self.driver.pk]), data), reverse('drivers'))
        self.driver.refresh_from_db()
        self.assertEqual(self.driver.name,'Updated Driver')
        self.assertEqual(set(self.driver.routes.values_list('pk', flat=True)),{self.route.pk,second.pk})
        self.assertContains(self.client.get(reverse('driver_detail', args=[self.driver.pk])), 'Second Route')

    def test_foreign_route_rejected_without_changing_driver_or_routes(self):
        self.client.force_login(self.manager)
        self.driver.routes.add(self.route)
        data=self.data();data['routes']=[self.foreign.pk]
        response=self.client.post(reverse('edit_drivers', args=[self.driver.pk]),data)
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['form'].errors)
        self.driver.refresh_from_db()
        self.assertEqual(self.driver.name,'Example Driver')
        self.assertEqual(list(self.driver.routes.values_list('pk',flat=True)),[self.route.pk])

    def test_staff_can_read_but_cannot_edit_and_other_sacco_cannot_read(self):
        url=reverse('driver_detail',args=[self.driver.pk])
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(url),'Example Driver')
        self.assertNotContains(self.client.get(url),'Edit details and routes')
        self.assertEqual(self.client.post(reverse('edit_drivers',args=[self.driver.pk]),self.data()).status_code,403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code,404)

    def test_inactive_routes_preserve_existing_links_but_cannot_be_added(self):
        self.route.is_active=False;self.route.save()
        self.client.force_login(self.manager)
        response=self.client.post(reverse('edit_drivers',args=[self.driver.pk]),self.data())
        self.assertTrue(response.context['form'].errors)
        self.driver.routes.add(self.route)
        self.assertRedirects(self.client.post(reverse('edit_drivers',args=[self.driver.pk]),self.data()),reverse('drivers'))
