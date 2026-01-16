DROP TABLE IF EXISTS commit;
DROP TABLE IF EXISTS language;
DROP TABLE IF EXISTS license;
DROP TABLE IF EXISTS repository_languages;
DROP TABLE IF EXISTS repository_license;
DROP TABLE IF EXISTS repository_topics;
DROP TABLE IF EXISTS repository;
DROP TABLE IF EXISTS star;
DROP TABLE IF EXISTS ticket;
DROP TABLE IF EXISTS topic;
DROP TABLE IF EXISTS users;

CREATE TABLE commit (
    repository_id integer,
    hash VARCHAR,
    created_by varchar,
    message varchar,
    created_at timestamp,
    PRIMARY KEY (repository_id, hash)
);


CREATE TABLE language (
    id serial PRIMARY KEY,
    name varchar
);

CREATE TABLE license (
    id serial PRIMARY KEY,
    name varchar,
    description varchar
);

CREATE TABLE repository (
    id serial PRIMARY KEY,
    name varchar,
    owner varchar,
    is_archived boolean,
    disk_usage_kb bigint,
    description varchar,
    created_at timestamp,
    pushed_at timestamp,
    code_of_conduct varchar
);

CREATE TABLE repository_languages (
    repository_id integer,
    language_id integer,
    size bigint,
    is_primary boolean,
    PRIMARY KEY (repository_id, language_id)
);


CREATE TABLE repository_license (
    repository_id integer,
    license_id integer,
    PRIMARY KEY (repository_id, license_id)
);



CREATE TABLE repository_topics (
    repository_id integer,
    topic_id integer,
    PRIMARY KEY (repository_id, topic_id)
);



CREATE TABLE star (
    repository_id integer,
    username varchar,
    starred_at timestamp,
    PRIMARY KEY (repository_id, username)
);




CREATE TABLE ticket (
    repository_id integer,
    ticket_id integer,
    created_by varchar,
    type varchar,
    status varchar,
    opened_at timestamp,
    closed_at timestamp,
    title varchar,
    data varchar,
    PRIMARY KEY (repository_id, ticket_id)
);




CREATE TABLE topic (
    id serial PRIMARY KEY,
    name varchar
);

CREATE TABLE users (
    username varchar PRIMARY KEY,
    email varchar,
    created_at timestamp,
    bio varchar
);


/*
adding foreign keys
*/

/*

alter table commit add constraint fk_commit_repository foreign key  (repository_id) references repository(id);
alter table repository_languages add constraint fk_rp_language foreign key  (language_id) references language(id);
alter table repository_languages add constraint fk_rp_repository foreign key  (repository_id) references repository(id);
alter table repository_topics add constraint fk_rt_topic foreign key  (topic_id) references topic(id);
alter table repository_topics add constraint fk_rt_repository foreign key  (repository_id) references repository(id);
alter table star add constraint fk_star_repository foreign key  (repository_id) references repository(id);
alter table star add constraint fk_star_users foreign key  (username) references users(username);
alter table ticket add constraint fk_ticket_repository foreign key  (repository_id) references repository(id);
alter table ticket add constraint fk_ticket_users foreign key  (created_by) references users(username);
alter table repository_license add constraint fk_rl_repository foreign key  (repository_id) references repository(id);
alter table repository_license add constraint fk_rl_license foreign key  (license_id) references license(id);
alter table repository add constraint fk_rp_owner foreign key  (owner) references users(username);

*/
