# Copyright (C) 2026 by the Free Software Foundation, Inc.
#
# This file is part of mailman.client.
#
# mailman.client is free software: you can redistribute it and/or modify it
# under the terms of the GNU Lesser General Public License as published by the
# Free Software Foundation, version 3 of the License.
#
# mailman.client is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU Lesser General Public
# License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with mailman.client.  If not, see <http://www.gnu.org/licenses/>.

"""Caller-supplied values must stay inside a single REST path segment.

The connection resolves request paths with urljoin(), which collapses '.'
and '..' segments, so an unquoted value such as '../../other/held/7' would
otherwise address a different resource with the admin credential.
"""

import unittest
from unittest import mock
from urllib.parse import urljoin

from mailmanclient import Client
from mailmanclient.asyncobjects.mailinglist import (
    MailingList as AsyncMailingList)
from mailmanclient.restbase.base import quote_path_segment
from mailmanclient.restobjects.ban import Bans
from mailmanclient.restobjects.configuration import Configuration
from mailmanclient.restobjects.mailinglist import MailingList

BASE = 'http://localhost:9001/3.1/'
LIST_DATA = {
    'fqdn_listname': 'a@example.org',
    'list_id': 'a.example.org',
    'self_link': BASE + 'lists/a.example.org',
}
TRAVERSAL = '../../b.example.org/held/7'
QUOTED_TRAVERSAL = '..%2F..%2Fb.example.org%2Fheld%2F7'


class _Response:
    status_code = 200
    content = b'{}'

    def json(self):
        return {'self_link': BASE + 'users/1', 'entries': [], 'total_size': 0}


class TestQuotePathSegment(unittest.TestCase):

    def test_plain_values_unchanged(self):
        self.assertEqual(quote_path_segment('anne@example.org'),
                         'anne@example.org')
        self.assertEqual(quote_path_segment('a.example.org'), 'a.example.org')
        self.assertEqual(quote_path_segment(7), '7')

    def test_path_metacharacters_are_encoded(self):
        self.assertEqual(
            quote_path_segment('"/../../b.example.org?@q"@x.example'),
            '%22%2F..%2F..%2Fb.example.org%3F@q%22@x.example')
        self.assertEqual(quote_path_segment('a#b'), 'a%23b')
        self.assertEqual(quote_path_segment('a\\b'), 'a%5Cb')

    def test_dot_segments_and_empty_rejected(self):
        for value in ('.', '..', ''):
            with self.assertRaises(ValueError):
                quote_path_segment(value)


class _CapturingTestCase(unittest.TestCase):
    """Record the absolute URL of every request the client would send."""

    def setUp(self):
        self.urls = []
        patcher = mock.patch(
            'mailmanclient.restbase.connection.request',
            side_effect=self._record)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = Client(BASE, 'restadmin', 'restpass')
        self.mlist = MailingList(
            self.client._connection, LIST_DATA['self_link'], dict(LIST_DATA))

    def _record(self, **params):
        self.urls.append((params['method'], params['url']))
        return _Response()

    def assertOnlyRequest(self, method, url):
        self.assertEqual(self.urls, [(method, url)])


class TestClientPaths(_CapturingTestCase):

    def test_get_user(self):
        self.client.get_user('"/../victim@example.net?"@x.example')
        self.assertOnlyRequest(
            'GET',
            BASE + 'users/%22%2F..%2Fvictim@example.net%3F%22@x.example')

    def test_get_address(self):
        self.client.get_address(TRAVERSAL)
        self.assertOnlyRequest('GET', BASE + 'addresses/' + QUOTED_TRAVERSAL)

    def test_get_list(self):
        self.client.get_list(TRAVERSAL)
        self.assertOnlyRequest('GET', BASE + 'lists/' + QUOTED_TRAVERSAL)

    def test_delete_list(self):
        self.client.delete_list(TRAVERSAL)
        self.assertOnlyRequest('DELETE', BASE + 'lists/' + QUOTED_TRAVERSAL)

    def test_get_domain(self):
        self.client.get_domain(TRAVERSAL)
        self.assertOnlyRequest('GET', BASE + 'domains/' + QUOTED_TRAVERSAL)

    def test_delete_domain(self):
        self.client.delete_domain(TRAVERSAL)
        self.assertOnlyRequest('DELETE', BASE + 'domains/' + QUOTED_TRAVERSAL)

    def test_get_list_page_mail_host(self):
        self.client.get_list_page(mail_host=TRAVERSAL)
        method, url = self.urls[0]
        self.assertTrue(url.startswith(
            BASE + 'domains/' + QUOTED_TRAVERSAL + '/lists'), url)

    def test_dot_segment_sends_nothing(self):
        for call in (self.client.get_user, self.client.get_address,
                     self.client.get_list, self.client.delete_list,
                     self.client.get_domain, self.client.delete_domain):
            with self.assertRaises(ValueError):
                call('..')
        self.assertEqual(self.urls, [])

    def test_configuration_name(self):
        conf = Configuration(self.client._connection, TRAVERSAL)
        self.assertEqual(
            urljoin(BASE, conf._url),
            BASE + 'system/configuration/' + QUOTED_TRAVERSAL)


class TestMailingListPaths(_CapturingTestCase):

    LIST = BASE + 'lists/a@example.org/'
    LIST_ID = BASE + 'lists/a.example.org/'

    def test_get_request(self):
        self.mlist.get_request(TRAVERSAL)
        self.assertOnlyRequest(
            'GET', self.LIST + 'requests/' + QUOTED_TRAVERSAL)

    def test_moderate_request(self):
        self.mlist.moderate_request(TRAVERSAL, 'accept')
        self.assertOnlyRequest(
            'POST', self.LIST_ID + 'requests/' + QUOTED_TRAVERSAL)

    def test_moderate_message(self):
        for action in (self.mlist.accept_message, self.mlist.reject_message,
                       self.mlist.discard_message):
            self.urls.clear()
            action(TRAVERSAL)
            self.assertOnlyRequest(
                'POST', self.LIST + 'held/' + QUOTED_TRAVERSAL)

    def test_get_held_message(self):
        held = self.mlist.get_held_message(TRAVERSAL)
        self.assertEqual(urljoin(BASE, held._url),
                         self.LIST + 'held/' + QUOTED_TRAVERSAL)

    def test_unsubscribe(self):
        self.mlist.unsubscribe('"/../../../b.example.org?@q"@x.example')
        self.assertOnlyRequest(
            'DELETE', self.LIST_ID +
            'member/%22%2F..%2F..%2F..%2Fb.example.org%3F@q%22@x.example')

    def test_remove_role(self):
        self.mlist.remove_role('owner', TRAVERSAL)
        self.assertOnlyRequest(
            'DELETE', self.LIST + 'owner/' + QUOTED_TRAVERSAL)

    def test_remove_role_quotes_role(self):
        self.mlist.remove_role('../../b.example.org', 'x@example.org')
        self.assertOnlyRequest(
            'DELETE', self.LIST + '..%2F..%2Fb.example.org/x@example.org')

    def test_get_member(self):
        self.mlist.get_member(TRAVERSAL)
        self.assertOnlyRequest(
            'GET', self.LIST_ID + 'member/' + QUOTED_TRAVERSAL)

    def test_get_roster(self):
        self.mlist.get_roster('../../b.example.org/roster/member')
        method, url = self.urls[0]
        self.assertTrue(url.startswith(
            self.LIST_ID +
            'roster/..%2F..%2Fb.example.org%2Froster%2Fmember'), url)

    def test_bare_dot_segments_send_nothing(self):
        # The previous quote(value, '@') calls let a bare '..' through,
        # which turned remove_role() into DELETE lists/<list>.
        for call in (
                self.mlist.get_request, self.mlist.get_held_message,
                self.mlist.accept_message, self.mlist.unsubscribe,
                self.mlist.get_member,
                lambda v: self.mlist.moderate_request(v, 'accept'),
                lambda v: self.mlist.remove_role('owner', v),
                lambda v: self.mlist.remove_role(v, 'x@example.org'),
                self.mlist.get_roster):
            for value in ('.', '..'):
                with self.assertRaises(ValueError):
                    call(value)
        self.assertEqual(self.urls, [])

    def test_ban_membership(self):
        bans = Bans(self.client._connection, self.LIST_ID + 'bans',
                    mlist=self.mlist)
        # The fake server answers 200 to everything; only the URL matters.
        bans.__contains__(TRAVERSAL)
        self.assertOnlyRequest(
            'GET', self.LIST_ID + 'bans/' + QUOTED_TRAVERSAL)
        self.urls.clear()
        # A bare dot segment can never be a ban; answer without a request.
        self.assertNotIn('..', bans)
        self.assertEqual(self.urls, [])


class TestAsyncMailingListPaths(unittest.IsolatedAsyncioTestCase):

    async def test_get_roster(self):
        connection = mock.Mock()
        connection.call = mock.AsyncMock(return_value=(None, {}))
        mlist = AsyncMailingList(connection, dict(LIST_DATA))
        await mlist.get_roster('../../b.example.org/roster/member')
        connection.call.assert_awaited_once_with(
            'lists/a@example.org/roster/..%2F..%2Fb.example.org%2Froster'
            '%2Fmember')
        with self.assertRaises(ValueError):
            await mlist.get_roster('..')
