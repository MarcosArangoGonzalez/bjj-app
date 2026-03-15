package es.udc.bjjapp.backend.model.entities;

import jakarta.persistence.*;

@Entity
@Table(name = "Users")
public class User {

	public enum RoleType {
		USER, PROFESSOR, ADMIN
	}

	public enum BeltType {
		WHITE, BLUE, PURPLE, BROWN, BLACK
	}

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Long id;

	@Column(name = "username", nullable = false, length = 60)
	private String userName;

	@Column(name = "password", nullable = false, length = 60)
	private String password;

	@Column(name = "firstname", nullable = false, length = 60)
	private String firstName;

	@Column(name = "lastname", nullable = false, length = 60)
	private String lastName;

	@Column(name = "email", nullable = false, length = 60)
	private String email;

	@Enumerated(EnumType.STRING)
	@Column(name = "belt", nullable = false)
	private BeltType belt = BeltType.WHITE;

	@Column(name = "role", nullable = false)
	private RoleType role;

	public User() {
	}

	public User(String userName, String password, String firstName, String lastName, String email, BeltType belt) {
		this.userName = userName;
		this.password = password;
		this.firstName = firstName;
		this.lastName = lastName;
		this.email = email;
		this.belt = belt != null ? belt : BeltType.WHITE;
	}

	public Long getId() {
		return id;
	}

	public void setId(Long id) {
		this.id = id;
	}

	public String getUserName() {
		return userName;
	}

	public void setUserName(String userName) {
		this.userName = userName;
	}

	public String getPassword() {
		return password;
	}

	public void setPassword(String password) {
		this.password = password;
	}

	public String getFirstName() {
		return firstName;
	}

	public void setFirstName(String firstName) {
		this.firstName = firstName;
	}

	public String getLastName() {
		return lastName;
	}

	public void setLastName(String lastName) {
		this.lastName = lastName;
	}

	public String getEmail() {
		return email;
	}

	public void setEmail(String email) {
		this.email = email;
	}

	public RoleType getRole() {
		return role;
	}

	public void setRole(RoleType role) {
		this.role = role;
	}

	public BeltType getBelt() {
		return belt;
	}

	public void setBelt(BeltType belt) {
		this.belt = belt;
	}

}
