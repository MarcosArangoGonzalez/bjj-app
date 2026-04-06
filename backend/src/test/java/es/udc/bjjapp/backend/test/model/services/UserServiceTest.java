package es.udc.bjjapp.backend.test.model.services;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import es.udc.bjjapp.backend.model.entities.User;
import es.udc.bjjapp.backend.model.exceptions.DuplicateInstanceException;
import es.udc.bjjapp.backend.model.exceptions.IncorrectLoginException;
import es.udc.bjjapp.backend.model.exceptions.IncorrectPasswordException;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;
import es.udc.bjjapp.backend.model.services.UserService;

import static org.junit.jupiter.api.Assertions.*;

import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@Testcontainers
@ActiveProfiles("test")
@Transactional
class UserServiceTest {

	@Container
	@ServiceConnection
	static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("pgvector/pgvector:pg16")
			.withInitScript("init-pgvector.sql");

	private final Long NON_EXISTENT_ID = Long.valueOf(-1);

	@Autowired
	private UserService userService;

	private User createUser(String userName) {
		return new User(userName, "password", "firstName", "lastName", userName + "@" + userName + ".com",
				User.BeltType.WHITE);
	}

	@Test
	public void testSignUpAndLoginFromId() throws DuplicateInstanceException, InstanceNotFoundException {

		User user = createUser("user");

		userService.signUp(user);

		User loggedInUser = userService.loginFromId(user.getId());

		assertEquals(user, loggedInUser);
		assertEquals(User.RoleType.USER, user.getRole());

	}

	@Test
	public void testSignUpDuplicatedUserName() throws DuplicateInstanceException {

		User user = createUser("user");

		userService.signUp(user);
		assertThrows(DuplicateInstanceException.class, () -> userService.signUp(user));

	}

	@Test
	public void testSignUpDuplicatedEmail() throws DuplicateInstanceException {

		User user = createUser("user");
		User user2 = createUser("user2");
		user2.setEmail(user.getEmail()); // Same email

		userService.signUp(user);
		assertThrows(DuplicateInstanceException.class, () -> userService.signUp(user2));

	}

	@Test
	public void testLoginFromNonExistentId() {
		assertThrows(InstanceNotFoundException.class, () -> userService.loginFromId(NON_EXISTENT_ID));
	}

	@Test
	public void testLogin() throws DuplicateInstanceException, IncorrectLoginException {

		User user = createUser("user");
		String clearPassword = user.getPassword();

		userService.signUp(user);

		User loggedInUser = userService.login(user.getUserName(), clearPassword);

		assertEquals(user, loggedInUser);

	}

	@Test
	public void testLoginWithIncorrectPassword() throws DuplicateInstanceException {

		User user = createUser("user");
		String clearPassword = user.getPassword();

		userService.signUp(user);
		assertThrows(IncorrectLoginException.class, () -> userService.login(user.getUserName(), 'X' + clearPassword));

	}

	@Test
	public void testLoginWithNonExistentUserName() {
		assertThrows(IncorrectLoginException.class, () -> userService.login("X", "Y"));
	}

	@Test
	public void testUpdateProfile() throws InstanceNotFoundException, DuplicateInstanceException {

		User user = createUser("user");

		userService.signUp(user);

		String newFirstName = 'X' + user.getFirstName();
		String newLastName = 'X' + user.getLastName();
		String newEmail = 'X' + user.getEmail();

		userService.updateProfile(user.getId(), newFirstName, newLastName, newEmail, User.BeltType.BLUE);

		User updatedUser = userService.loginFromId(user.getId());

		assertEquals(newFirstName, updatedUser.getFirstName());
		assertEquals(newLastName, updatedUser.getLastName());
		assertEquals(newEmail, updatedUser.getEmail());
		assertEquals(User.BeltType.BLUE, updatedUser.getBelt());

	}

	@Test
	public void testUpdateProfileWithNonExistentId() {
		assertThrows(InstanceNotFoundException.class,
				() -> userService.updateProfile(NON_EXISTENT_ID, "X", "X", "X", User.BeltType.BLUE));
	}

	@Test
	public void testChangePassword() throws DuplicateInstanceException, InstanceNotFoundException,
			IncorrectPasswordException, IncorrectLoginException {

		User user = createUser("user");
		String oldPassword = user.getPassword();
		String newPassword = 'X' + oldPassword;

		userService.signUp(user);
		userService.changePassword(user.getId(), oldPassword, newPassword);
		userService.login(user.getUserName(), newPassword);

	}

	@Test
	public void testChangePasswordWithNonExistentId() {
		assertThrows(InstanceNotFoundException.class, () -> userService.changePassword(NON_EXISTENT_ID, "X", "Y"));
	}

	@Test
	public void testChangePasswordWithIncorrectPassword() throws DuplicateInstanceException {

		User user = createUser("user");
		String oldPassword = user.getPassword();
		String newPassword = 'X' + oldPassword;

		userService.signUp(user);
		assertThrows(IncorrectPasswordException.class,
				() -> userService.changePassword(user.getId(), 'Y' + oldPassword, newPassword));

	}

}
